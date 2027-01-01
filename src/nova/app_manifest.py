"""App permissions/signing/packaging/update manifest model (U9-4)."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any

PERMISSIONS = {"camera","microphone","filesystem.read","filesystem.write","network","notifications","location"}

@dataclass(frozen=True)
class AppManifest:
    name: str
    version: str
    permissions: tuple[str,...] = ()
    signed: bool = False
    update_url: str | None = None

    def validate(self) -> None:
        if not self.name or not self.version:
            raise ValueError("name/version required")
        bad = [p for p in self.permissions if p not in PERMISSIONS]
        if bad:
            raise ValueError(f"unknown permissions: {bad}")
        if self.update_url is not None and not (self.update_url.startswith("https://") or self.update_url.startswith("file://")):
            raise ValueError("update_url must be https:// or file://")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
