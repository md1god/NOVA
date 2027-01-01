from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import hashlib
import hmac
import json
from pathlib import Path, PurePosixPath
import zipfile


MANIFEST_NAME = "nova-deployment.json"
_SHA256 = set("0123456789abcdef")


@dataclass(frozen=True)
class DeployArtifact:
    name: str
    path: str
    sha256: str

    def validate(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("artifact name required")
        if (
            not isinstance(self.path, str)
            or not self.path
            or "\\" in self.path
            or "\x00" in self.path
        ):
            raise ValueError("artifact path must be a safe relative POSIX path")
        path = PurePosixPath(self.path)
        if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
            raise ValueError("artifact path must not be absolute or traverse directories")
        if path.as_posix() != self.path:
            raise ValueError("artifact path must be normalized")
        if (
            not isinstance(self.sha256, str)
            or len(self.sha256) != 64
            or any(c.lower() not in _SHA256 for c in self.sha256)
        ):
            raise ValueError("artifact sha256 must be 64 hexadecimal characters")


def _manifest_body(artifacts: list[DeployArtifact], signer: str) -> bytes:
    items = [{"name": a.name, "path": a.path, "sha256": a.sha256} for a in artifacts]
    return json.dumps({"signer": signer, "artifacts": items}, sort_keys=True, separators=(",", ":")).encode()


def sign_manifest(
    artifacts: list[DeployArtifact],
    signer: str,
    signing_key: bytes | None = None,
    *,
    key_id: str = "default",
) -> dict:
    """Create the legacy-compatible manifest digest and optional HMAC signature."""
    if not isinstance(signer, str) or not signer.strip():
        raise ValueError("signer required")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("at least one artifact is required")
    paths = set()
    names = set()
    for artifact in artifacts:
        artifact.validate()
        if artifact.path in paths or artifact.name in names:
            raise ValueError("duplicate artifact name or path")
        paths.add(artifact.path)
        names.add(artifact.name)
    items = [{"name": a.name, "path": a.path, "sha256": a.sha256} for a in artifacts]
    digest = hashlib.sha256(_manifest_body(artifacts, signer)).hexdigest()
    manifest = {"signer": signer, "artifacts": items, "manifest_sha256": digest}
    if signing_key is not None:
        if not isinstance(signing_key, bytes) or not signing_key:
            raise ValueError("signing_key must be non-empty bytes")
        if not isinstance(key_id, str) or not key_id.strip():
            raise ValueError("key_id required")
        signature = hmac.new(signing_key, digest.encode("ascii"), hashlib.sha256).hexdigest()
        manifest["signature"] = {
            "format": "nova-deploy-signature/0.1",
            "algorithm": "hmac-sha256",
            "key_id": key_id,
            "value": signature,
        }
    return manifest


def verify_manifest_signature(manifest: dict, signing_key: bytes) -> bool:
    if not isinstance(signing_key, bytes) or not signing_key:
        raise ValueError("signing_key must be non-empty bytes")
    try:
        artifacts = [
            DeployArtifact(name=item["name"], path=item["path"], sha256=item["sha256"])
            for item in manifest["artifacts"]
        ]
        expected = sign_manifest(artifacts, manifest["signer"])
        signature = manifest["signature"]
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("invalid deployment manifest or missing signature") from exc
    if not hmac.compare_digest(expected["manifest_sha256"], str(manifest.get("manifest_sha256", ""))):
        return False
    if signature.get("format") != "nova-deploy-signature/0.1" or signature.get("algorithm") != "hmac-sha256":
        raise ValueError("unsupported deployment signature")
    actual = hmac.new(signing_key, expected["manifest_sha256"].encode("ascii"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(actual, str(signature.get("value", "")))


def _zip_write(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def create_package(
    root: str | Path,
    artifacts: list[DeployArtifact],
    signer: str,
    signing_key: bytes,
    *,
    key_id: str = "default",
) -> bytes:
    """Build a deterministic ZIP package and sign its artifact manifest."""
    root_path = Path(root).resolve(strict=True)
    if not root_path.is_dir():
        raise ValueError("package root must be a directory")
    ordered = sorted(artifacts, key=lambda item: item.path)
    paths = {artifact.path for artifact in ordered}
    if MANIFEST_NAME in paths:
        raise ValueError(f"artifact path is reserved: {MANIFEST_NAME}")
    for path in paths:
        parts = PurePosixPath(path).parts
        if any("/".join(parts[:index]) in paths for index in range(1, len(parts))):
            raise ValueError(f"artifact path conflicts with a parent file: {path}")
    for artifact in ordered:
        artifact.validate()
    manifest = sign_manifest(ordered, signer, signing_key, key_id=key_id)
    payloads = []
    for artifact in ordered:
        source = (root_path / artifact.path).resolve(strict=True)
        try:
            source.relative_to(root_path)
        except ValueError as exc:
            raise ValueError(f"artifact escapes package root: {artifact.path}") from exc
        if not source.is_file():
            raise ValueError(f"artifact is not a regular file: {artifact.path}")
        data = source.read_bytes()
        if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), artifact.sha256.lower()):
            raise ValueError(f"artifact digest mismatch: {artifact.path}")
        payloads.append((artifact.path, data))

    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, data in payloads:
            _zip_write(archive, name, data)
        encoded_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        _zip_write(archive, MANIFEST_NAME, encoded_manifest)
    return output.getvalue()


def verify_package(package: bytes, signing_key: bytes) -> dict:
    """Verify package paths, artifact hashes, manifest digest, and HMAC signature."""
    if not isinstance(package, bytes):
        raise ValueError("package must be bytes")
    try:
        archive = zipfile.ZipFile(BytesIO(package), "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("invalid package archive") from exc
    with archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate package entries")
        for name in names:
            path = PurePosixPath(name)
            if path.is_absolute() or "\\" in name or "\x00" in name or any(part in ("", ".", "..") for part in path.parts):
                raise ValueError(f"unsafe package entry: {name}")
        if MANIFEST_NAME not in names:
            raise ValueError("deployment manifest missing")
        try:
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid deployment manifest") from exc
        if not verify_manifest_signature(manifest, signing_key):
            raise ValueError("deployment signature verification failed")
        artifact_paths = [item["path"] for item in manifest["artifacts"]]
        if len(artifact_paths) != len(set(artifact_paths)):
            raise ValueError("duplicate manifest artifact paths")
        if set(names) != set(artifact_paths) | {MANIFEST_NAME}:
            raise ValueError("package entries do not match manifest artifacts")
        for item in manifest["artifacts"]:
            artifact = DeployArtifact(**item)
            artifact.validate()
            actual = hashlib.sha256(archive.read(artifact.path)).hexdigest()
            if not hmac.compare_digest(actual, artifact.sha256.lower()):
                raise ValueError(f"packaged artifact digest mismatch: {artifact.path}")
        return manifest
