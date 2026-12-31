from __future__ import annotations
from dataclasses import dataclass, field

SUPPORTED_PERMISSIONS = {'filesystem','network','camera','microphone','notifications'}

@dataclass
class PermissionPolicy:
    granted: set[str] = field(default_factory=set)
    def grant(self, name: str) -> None:
        if name not in SUPPORTED_PERMISSIONS: raise ValueError(f'unknown permission: {name}')
        self.granted.add(name)
    def check(self, name: str) -> bool:
        if name not in SUPPORTED_PERMISSIONS: raise ValueError(f'unknown permission: {name}')
        return name in self.granted

@dataclass
class AccessibilityReport:
    labels_ok: bool
    contrast_ok: bool
    keyboard_ok: bool
    def ok(self) -> bool:
        return bool(self.labels_ok and self.contrast_ok and self.keyboard_ok)

@dataclass
class UpdateManifest:
    app: str
    version: str
    url: str
    sha256: str
    def validate(self) -> None:
        for k in ('app','version','url','sha256'):
            v=getattr(self,k)
            if not isinstance(v,str) or not v.strip(): raise ValueError(f'{k} required')
        if len(self.sha256) < 16: raise ValueError('sha256 too short')
