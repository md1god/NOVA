from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import hashlib
import hmac
import json
from pathlib import Path, PurePosixPath
import zipfile


MANIFEST_NAME = "nova-deployment.json"
MANIFEST_FORMAT = "nova-deployment-manifest/1.0"
SIGNATURE_FORMAT = "nova-deploy-signature/1.0"
_SHA256 = set("0123456789abcdef")
_MANIFEST_FIELDS = frozenset({
    "format", "signer", "permissions", "artifacts", "manifest_sha256", "signature"
})
_ARTIFACT_FIELDS = frozenset({"name", "path", "sha256"})
_SIGNATURE_FIELDS = frozenset({"format", "algorithm", "key_id", "value"})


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
    """Preserve the original unsigned digest format for legacy callers."""
    items = [{"name": a.name, "path": a.path, "sha256": a.sha256} for a in artifacts]
    return json.dumps({"signer": signer, "artifacts": items}, sort_keys=True, separators=(",", ":")).encode()


def load_strict_json(text: str):
    """Parse JSON, rejecting a repeated key at any depth.

    Parsers disagree on which duplicate wins, so a signed document must not
    have any.
    """
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key!r}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique)


def _canonical_json(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _signed_manifest_body(
    signer: str,
    permissions: list[str],
    artifacts: list[dict],
    key_id: str,
) -> dict:
    # The signature descriptor is included in the signed body; only the
    # derived digest and signature value are excluded to avoid recursion.
    return {
        "format": MANIFEST_FORMAT,
        "signer": signer,
        "permissions": permissions,
        "artifacts": artifacts,
        "signature": {
            "format": SIGNATURE_FORMAT,
            "algorithm": "hmac-sha256",
            "key_id": key_id,
        },
    }


def sign_manifest(
    artifacts: list[DeployArtifact],
    signer: str,
    signing_key: bytes | None = None,
    *,
    key_id: str = "default",
    permissions=(),
) -> dict:
    """Create a legacy digest or a versioned HMAC-signed complete manifest.

    Signed manifests bind the format, signer, permissions, artifact declarations,
    and signature metadata. Only the derived digest and signature value are
    excluded from the canonical signed body.
    """
    from .app_policy import validate_permissions

    if not isinstance(signer, str) or not signer.strip():
        raise ValueError("signer required")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("at least one artifact is required")
    paths = set()
    names = set()
    for artifact in artifacts:
        if not isinstance(artifact, DeployArtifact):
            raise ValueError("artifacts must contain DeployArtifact values")
        artifact.validate()
        if artifact.path in paths or artifact.name in names:
            raise ValueError("duplicate artifact name or path")
        paths.add(artifact.path)
        names.add(artifact.name)
    items = [{"name": a.name, "path": a.path, "sha256": a.sha256} for a in artifacts]
    normalized_permissions = list(validate_permissions(permissions))

    if signing_key is None:
        if normalized_permissions:
            raise ValueError("permissions require a signing key")
        digest = hashlib.sha256(_manifest_body(artifacts, signer)).hexdigest()
        return {"signer": signer, "artifacts": items, "manifest_sha256": digest}

    if not isinstance(signing_key, bytes) or not signing_key:
        raise ValueError("signing_key must be non-empty bytes")
    if not isinstance(key_id, str) or not key_id.strip():
        raise ValueError("key_id required")
    body = _signed_manifest_body(signer, normalized_permissions, items, key_id)
    digest = hashlib.sha256(_canonical_json(body)).hexdigest()
    signature_value = hmac.new(signing_key, digest.encode("ascii"), hashlib.sha256).hexdigest()
    manifest = dict(body)
    manifest["manifest_sha256"] = digest
    manifest["signature"] = {**body["signature"], "value": signature_value}
    return manifest


def verify_manifest_signature(manifest: dict, signing_key: bytes) -> bool:
    """Verify a strict v1.0 manifest; unknown fields and legacy signatures fail closed."""
    from .app_policy import validate_permissions

    if not isinstance(signing_key, bytes) or not signing_key:
        raise ValueError("signing_key must be non-empty bytes")
    if not isinstance(manifest, dict) or set(manifest) != _MANIFEST_FIELDS:
        raise ValueError("deployment manifest has missing or unknown fields")
    if manifest["format"] != MANIFEST_FORMAT:
        raise ValueError("unsupported deployment manifest format")
    signer = manifest["signer"]
    if not isinstance(signer, str) or not signer.strip():
        raise ValueError("signer required")

    raw_permissions = manifest["permissions"]
    if not isinstance(raw_permissions, list):
        raise ValueError("permissions must be a list")
    permissions = list(validate_permissions(raw_permissions))
    if permissions != raw_permissions:
        raise ValueError("permissions must use canonical sorted order")

    raw_artifacts = manifest["artifacts"]
    if not isinstance(raw_artifacts, list) or not raw_artifacts:
        raise ValueError("at least one artifact is required")
    artifacts = []
    for item in raw_artifacts:
        if not isinstance(item, dict) or set(item) != _ARTIFACT_FIELDS:
            raise ValueError("artifact has missing or unknown fields")
        artifact = DeployArtifact(**item)
        artifact.validate()
        artifacts.append(item)
    paths = [item["path"] for item in artifacts]
    names = [item["name"] for item in artifacts]
    if len(paths) != len(set(paths)) or len(names) != len(set(names)):
        raise ValueError("duplicate artifact name or path")

    signature = manifest["signature"]
    if not isinstance(signature, dict) or set(signature) != _SIGNATURE_FIELDS:
        raise ValueError("signature has missing or unknown fields")
    if (
        signature["format"] != SIGNATURE_FORMAT
        or signature["algorithm"] != "hmac-sha256"
        or not isinstance(signature["key_id"], str)
        or not signature["key_id"].strip()
        or not isinstance(signature["value"], str)
    ):
        raise ValueError("unsupported or malformed deployment signature")

    body = _signed_manifest_body(signer, permissions, artifacts, signature["key_id"])
    expected_digest = hashlib.sha256(_canonical_json(body)).hexdigest()
    supplied_digest = manifest["manifest_sha256"]
    if not isinstance(supplied_digest, str) or not hmac.compare_digest(expected_digest, supplied_digest):
        return False
    expected_signature = hmac.new(
        signing_key, expected_digest.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected_signature, signature["value"])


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
    permissions=(),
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
    manifest = sign_manifest(
        ordered, signer, signing_key, key_id=key_id, permissions=permissions
    )
    payloads = []
    total = 0
    for artifact in ordered:
        source = (root_path / artifact.path).resolve(strict=True)
        try:
            source.relative_to(root_path)
        except ValueError as exc:
            raise ValueError(f"artifact escapes package root: {artifact.path}") from exc
        if not source.is_file():
            raise ValueError(f"artifact is not a regular file: {artifact.path}")
        data = source.read_bytes()
        if len(data) > MAX_PACKAGE_ENTRY_BYTES:
            raise ValueError(f"artifact too large: {artifact.path}")
        total += len(data)
        if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), artifact.sha256.lower()):
            raise ValueError(f"artifact digest mismatch: {artifact.path}")
        payloads.append((artifact.path, data))
    # account for manifest entry roughly; enforce same limits as verify
    if len(payloads) + 1 > MAX_PACKAGE_ENTRIES:
        raise ValueError("package has too many entries")
    if total > MAX_PACKAGE_TOTAL_BYTES:
        raise ValueError("package uncompressed size exceeds limit")

    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, data in payloads:
            _zip_write(archive, name, data)
        encoded_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        _zip_write(archive, MANIFEST_NAME, encoded_manifest)
    return output.getvalue()


MAX_PACKAGE_ENTRIES = 1024
MAX_PACKAGE_ENTRY_BYTES = 64 * 1024 * 1024
MAX_PACKAGE_TOTAL_BYTES = 128 * 1024 * 1024


def verify_package(package: bytes, signing_key: bytes) -> dict:
    """Verify package paths, artifact hashes, manifest digest, and HMAC signature."""
    if not isinstance(package, bytes):
        raise ValueError("package must be bytes")
    if len(package) > MAX_PACKAGE_TOTAL_BYTES:
        raise ValueError("package archive exceeds size limit")
    try:
        archive = zipfile.ZipFile(BytesIO(package), "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("invalid package archive") from exc
    with archive:
        names = archive.namelist()
        if len(names) > MAX_PACKAGE_ENTRIES:
            raise ValueError("package has too many entries")
        total_uncompressed = 0
        for info in archive.infolist():
            if info.file_size < 0 or info.compress_size < 0:
                raise ValueError("invalid package entry size")
            if info.file_size > MAX_PACKAGE_ENTRY_BYTES:
                raise ValueError(f"package entry too large: {info.filename}")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_PACKAGE_TOTAL_BYTES:
                raise ValueError("package uncompressed size exceeds limit")
        if len(names) != len(set(names)):
            raise ValueError("duplicate package entries")
        for name in names:
            path = PurePosixPath(name)
            if path.is_absolute() or "\\" in name or "\x00" in name or any(part in ("", ".", "..") for part in path.parts):
                raise ValueError(f"unsafe package entry: {name}")
        if MANIFEST_NAME not in names:
            raise ValueError("deployment manifest missing")
        def _read_limited(name: str) -> bytes:
            info = archive.getinfo(name)
            if info.file_size > MAX_PACKAGE_ENTRY_BYTES:
                raise ValueError(f"package entry too large: {name}")
            with archive.open(name) as fh:
                data = fh.read(MAX_PACKAGE_ENTRY_BYTES + 1)
            if len(data) > MAX_PACKAGE_ENTRY_BYTES:
                raise ValueError(f"package entry too large: {name}")
            return data
        try:
            manifest = load_strict_json(_read_limited(MANIFEST_NAME).decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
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
            actual = hashlib.sha256(_read_limited(artifact.path)).hexdigest()
            if not hmac.compare_digest(actual, artifact.sha256.lower()):
                raise ValueError(f"packaged artifact digest mismatch: {artifact.path}")
        return manifest
