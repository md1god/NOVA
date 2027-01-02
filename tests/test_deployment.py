import hashlib
import json
import os
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from nova.deployment import (
    MANIFEST_NAME, DeployArtifact, create_package, sign_manifest,
    verify_manifest_signature, verify_package,
)


ROOT = Path(__file__).resolve().parents[1]
KEY = b"ephemeral-test-key-only"


class DeployTests(unittest.TestCase):
    def test_legacy_manifest_digest_and_invalid_artifact(self):
        manifest = sign_manifest([DeployArtifact("app", "dist/app.bin", "0" * 64)], "ci")
        self.assertEqual(len(manifest["manifest_sha256"]), 64)
        legacy_body = json.dumps(
            {"signer": "ci", "artifacts": [{"name": "app", "path": "dist/app.bin", "sha256": "0" * 64}]},
            sort_keys=True, separators=(",", ":"),
        ).encode()
        self.assertEqual(manifest["manifest_sha256"], hashlib.sha256(legacy_body).hexdigest())
        self.assertEqual(manifest["signer"], "ci")
        with self.assertRaises(ValueError):
            sign_manifest([DeployArtifact("a", "b", "bad")], "ci")
        with self.assertRaisesRegex(ValueError, "traverse"):
            DeployArtifact("app", "../escape", "0" * 64).validate()

    def test_hmac_signature_covers_permissions_and_rejects_unknown_fields(self):
        artifact = DeployArtifact("app", "app.bin", "a" * 64)
        signed = sign_manifest(
            [artifact], "release-ci", KEY, key_id="test",
            permissions=["filesystem"],
        )
        self.assertTrue(verify_manifest_signature(signed, KEY))
        self.assertFalse(verify_manifest_signature(signed, b"wrong-key"))

        changed_artifact = json.loads(json.dumps(signed))
        changed_artifact["artifacts"][0]["sha256"] = "b" * 64
        self.assertFalse(verify_manifest_signature(changed_artifact, KEY))

        changed_permissions = json.loads(json.dumps(signed))
        changed_permissions["permissions"] = ["camera", "network"]
        self.assertFalse(verify_manifest_signature(changed_permissions, KEY))

        unknown_manifest_field = json.loads(json.dumps(signed))
        unknown_manifest_field["unsigned_extension"] = "not covered"
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            verify_manifest_signature(unknown_manifest_field, KEY)

        unknown_artifact_field = json.loads(json.dumps(signed))
        unknown_artifact_field["artifacts"][0]["permissions"] = ["camera"]
        with self.assertRaisesRegex(ValueError, "artifact has"):
            verify_manifest_signature(unknown_artifact_field, KEY)

        unknown_signature_field = json.loads(json.dumps(signed))
        unknown_signature_field["signature"]["note"] = "untrusted"
        with self.assertRaisesRegex(ValueError, "signature has"):
            verify_manifest_signature(unknown_signature_field, KEY)

    def test_deterministic_package_and_payload_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = b"nova release"
            (root / "app.bin").write_bytes(payload)
            artifact = DeployArtifact("app", "app.bin", hashlib.sha256(payload).hexdigest())
            first = create_package(root, [artifact], "release-ci", KEY)
            second = create_package(root, [artifact], "release-ci", KEY)
            self.assertEqual(first, second)
            verified = verify_package(first, KEY)
            self.assertEqual(verified["artifacts"][0]["path"], "app.bin")
            tampered = bytearray(first)
            tampered[-10] ^= 1
            with self.assertRaises(ValueError):
                verify_package(bytes(tampered), KEY)

    def test_package_rejects_permissions_added_after_signing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = b"permission-bound release"
            (root / "app.bin").write_bytes(payload)
            artifact = DeployArtifact("app", "app.bin", hashlib.sha256(payload).hexdigest())
            package = create_package(
                root, [artifact], "release-ci", KEY, permissions=["filesystem"]
            )

            with zipfile.ZipFile(BytesIO(package), "r") as archive:
                entries = {name: archive.read(name) for name in archive.namelist()}
            manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
            manifest["permissions"] = ["camera", "network"]
            entries[MANIFEST_NAME] = json.dumps(
                manifest, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")

            tampered_output = BytesIO()
            with zipfile.ZipFile(tampered_output, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, data in entries.items():
                    archive.writestr(name, data)

            with self.assertRaisesRegex(ValueError, "signature verification failed"):
                verify_package(tampered_output.getvalue(), KEY)

    def test_package_rejects_duplicate_keys_at_every_level(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a").write_bytes(b"x")
            artifact = DeployArtifact("a", "a", hashlib.sha256(b"x").hexdigest())
            package = create_package(root, [artifact], "me", b"k")
            with zipfile.ZipFile(BytesIO(package)) as source:
                manifest = source.read("nova-deployment.json").decode("utf-8")
            forged = {
                "manifest": '{"permissions":["camera"],' + manifest[1:],
                "artifact": manifest.replace('[{', '[{"name":"other",', 1),
                "signature": manifest.replace('"signature":{', '"signature":{"key_id":"other",', 1),
            }
            for level, text in forged.items():
                with self.subTest(level=level):
                    self.assertNotEqual(text, manifest)
                    output = BytesIO()
                    with zipfile.ZipFile(output, "w") as target:
                        target.writestr("a", b"x")
                        target.writestr("nova-deployment.json", text)
                    with self.assertRaises(ValueError):
                        verify_package(output.getvalue(), b"k")


    def test_create_package_enforces_size_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.bin").write_bytes(b"x")
            artifact = DeployArtifact("a", "a.bin", hashlib.sha256(b"x").hexdigest())
            import nova.deployment as dep
            old = dep.MAX_PACKAGE_ENTRY_BYTES
            try:
                dep.MAX_PACKAGE_ENTRY_BYTES = 0
                with self.assertRaisesRegex(ValueError, "too large"):
                    create_package(root, [artifact], "ci", KEY)
            finally:
                dep.MAX_PACKAGE_ENTRY_BYTES = old
    def test_package_rejects_unknown_manifest_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = b"strict manifest"
            (root / "app.bin").write_bytes(payload)
            artifact = DeployArtifact("app", "app.bin", hashlib.sha256(payload).hexdigest())
            package = create_package(root, [artifact], "release-ci", KEY)
            with zipfile.ZipFile(BytesIO(package), "r") as archive:
                entries = {name: archive.read(name) for name in archive.namelist()}
            manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
            manifest["untrusted"] = "must be rejected"
            entries[MANIFEST_NAME] = json.dumps(manifest).encode("utf-8")
            tampered_output = BytesIO()
            with zipfile.ZipFile(tampered_output, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, data in entries.items():
                    archive.writestr(name, data)
            with self.assertRaisesRegex(ValueError, "unknown fields"):
                verify_package(tampered_output.getvalue(), KEY)

    def test_package_rejects_symlink_escape_and_wrong_digest(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            secret = Path(outside) / "secret.bin"
            secret.write_bytes(b"outside")
            (root / "link.bin").symlink_to(secret)
            link_artifact = DeployArtifact("outside", "link.bin", hashlib.sha256(b"outside").hexdigest())
            with self.assertRaisesRegex(ValueError, "escapes package root"):
                create_package(root, [link_artifact], "ci", KEY)
            (root / "app.bin").write_bytes(b"actual")
            wrong = DeployArtifact("app", "app.bin", "0" * 64)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                create_package(root, [wrong], "ci", KEY)

    def test_verify_rejects_too_many_entries(self):
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for i in range(1025):
                archive.writestr(f"f{i}.txt", b"x")
        with self.assertRaisesRegex(ValueError, "too many entries"):
            verify_package(buf.getvalue(), b"k")

    def test_verify_rejects_oversized_entry(self):
        # oversized single entry (by declared/read size)
        import nova.deployment as dep
        old = dep.MAX_PACKAGE_ENTRY_BYTES
        try:
            dep.MAX_PACKAGE_ENTRY_BYTES = 16
            buf = BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr("big.bin", b"b" * 32)
            with self.assertRaisesRegex(ValueError, "too large|exceeds"):
                dep.verify_package(buf.getvalue(), b"k")
        finally:
            dep.MAX_PACKAGE_ENTRY_BYTES = old

    def test_sign_and_verify_cli_without_printing_signing_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = b"cli package"
            (root / "app.bin").write_bytes(payload)
            manifest = {
                "artifacts": [{
                    "name": "app", "path": "app.bin",
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }],
                "permissions": ["filesystem"],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            package_path = root / "release.zip"
            env = dict(os.environ)
            env["NOVA_DEPLOY_SIGNING_KEY"] = "cli-ephemeral-test-key"
            made = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_sign.py"),
                 "package", "ci", str(manifest_path), str(root), str(package_path)],
                text=True, capture_output=True, env=env, check=False,
            )
            self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            checked = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_sign.py"),
                 "verify", str(package_path)],
                text=True, capture_output=True, env=env, check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertIn('"verified": true', checked.stdout.lower())
            self.assertNotIn(env["NOVA_DEPLOY_SIGNING_KEY"], made.stdout + made.stderr + checked.stdout + checked.stderr)


if __name__ == "__main__":
    unittest.main()
