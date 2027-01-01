from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import hmac
import math
import re
from urllib.parse import urlsplit


SUPPORTED_PERMISSIONS = frozenset({
    "filesystem", "network", "camera", "microphone", "notifications"
})
_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")


def validate_permissions(permissions) -> tuple[str, ...]:
    if not isinstance(permissions, (list, tuple, set, frozenset)):
        raise ValueError("permissions must be a collection")
    values = tuple(permissions)
    if len(set(values)) != len(values):
        raise ValueError("duplicate permission")
    for name in values:
        if not isinstance(name, str) or name not in SUPPORTED_PERMISSIONS:
            raise ValueError(f"unsupported permission: {name!r}")
    return tuple(sorted(values))


@dataclass
class PermissionPolicy:
    """Explicit host-side allowlist for application permission checks."""

    granted: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.granted = set(validate_permissions(self.granted))

    def grant(self, name: str) -> None:
        validate_permissions([name])
        self.granted.add(name)

    def revoke(self, name: str) -> None:
        validate_permissions([name])
        self.granted.discard(name)

    def check(self, name: str) -> bool:
        validate_permissions([name])
        return name in self.granted

    def require(self, name: str) -> None:
        if not self.check(name):
            raise PermissionError(f"application permission denied: {name}")


@dataclass(frozen=True)
class AccessibilityReport:
    labels_ok: bool
    contrast_ok: bool
    keyboard_ok: bool
    issues: tuple[str, ...] = ()

    def ok(self) -> bool:
        return bool(self.labels_ok and self.contrast_ok and self.keyboard_ok and not self.issues)

    @classmethod
    def from_audit(
        cls,
        *,
        unlabeled_controls=(),
        contrast_ratios=(),
        keyboard_unreachable=(),
        minimum_contrast: float = 4.5,
    ) -> "AccessibilityReport":
        if not isinstance(minimum_contrast, (int, float)) or not math.isfinite(float(minimum_contrast)) or minimum_contrast < 1:
            raise ValueError("minimum_contrast must be a finite ratio of at least 1.0")
        issues = []
        unlabeled = tuple(unlabeled_controls)
        ratios = tuple(contrast_ratios)
        unreachable = tuple(keyboard_unreachable)
        if unlabeled:
            issues.append("unlabeled controls: " + ", ".join(map(str, unlabeled)))
        if not ratios:
            issues.append("no contrast measurements supplied")
        parsed_ratios = []
        for index, ratio in enumerate(ratios):
            try:
                value = float(ratio)
            except (TypeError, ValueError):
                issues.append(f"invalid contrast ratio at index {index}")
                continue
            parsed_ratios.append(value)
            if not math.isfinite(value) or value < minimum_contrast:
                issues.append(f"contrast ratio below {minimum_contrast:g} at index {index}")
        if unreachable:
            issues.append("keyboard-unreachable controls: " + ", ".join(map(str, unreachable)))
        contrast_ok = bool(ratios) and len(parsed_ratios) == len(ratios) and all(
            math.isfinite(value) and value >= minimum_contrast for value in parsed_ratios
        )
        return cls(
            labels_ok=not unlabeled,
            contrast_ok=contrast_ok,
            keyboard_ok=not unreachable,
            issues=tuple(issues),
        )


@dataclass(frozen=True)
class UpdateManifest:
    app: str
    version: str
    url: str
    sha256: str

    def validate(self) -> None:
        for key in ("app", "version", "url", "sha256"):
            value = getattr(self, key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} required")
        if not _VERSION.fullmatch(self.version):
            raise ValueError("version must use semantic versioning")
        if not _SHA256.fullmatch(self.sha256):
            raise ValueError("sha256 must be a 64-character hexadecimal digest")
        parsed = urlsplit(self.url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("update URL must be an HTTPS URL without embedded credentials")

    def verify_payload(self, payload: bytes) -> bool:
        self.validate()
        if not isinstance(payload, bytes):
            raise ValueError("update payload must be bytes")
        actual = hashlib.sha256(payload).hexdigest()
        if not hmac.compare_digest(actual, self.sha256.lower()):
            raise ValueError("update payload digest mismatch")
        return True
