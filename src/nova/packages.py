from __future__ import annotations
import hashlib, json
from dataclasses import dataclass

@dataclass(frozen=True)
class PackageManifest:
    name: str
    version: str
    deps: tuple[str, ...]

    def validate(self):
        if not self.name or '/' in self.name: raise ValueError('bad name')
        if not self.version: raise ValueError('bad version')
        for d in self.deps:
            if not d or ' ' in d: raise ValueError('bad dep')
    def digest(self):
        obj={'name':self.name,'version':self.version,'deps':list(self.deps)}
        b=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
        return hashlib.sha256(b).hexdigest()
