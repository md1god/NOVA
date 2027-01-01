import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from nova.deployment import (
    DeployArtifact, create_package, sign_manifest,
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

    def test_hmac_signature_verification_and_tamper_rejection(self):
        artifact = DeployArtifact("app", "app.bin", "a" * 64)
        signed = sign_manifest([artifact], "release-ci", KEY, key_id="test")
        self.assertTrue(verify_manifest_signature(signed, KEY))
        self.assertFalse(verify_manifest_signature(signed, b"wrong-key"))
        changed = json.loads(json.dumps(signed))
        changed["artifacts"][0]["sha256"] = "b" * 64
        self.assertFalse(verify_manifest_signature(changed, KEY))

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
