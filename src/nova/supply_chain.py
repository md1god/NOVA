from __future__ import annotations
import hashlib, json
from dataclasses import dataclass

@dataclass(frozen=True)
class Dependency:
    name: str
    version: str
    sha256: str

    def validate(self):
        if not self.name: raise ValueError('name required')
        if not self.version: raise ValueError('version required')
        if len(self.sha256) != 64: raise ValueError('sha256 required')


def make_lock(deps: list[Dependency]) -> dict:
    items=[]
    for d in sorted(deps, key=lambda x:(x.name,x.version,x.sha256)):
        d.validate(); items.append({'name':d.name,'version':d.version,'sha256':d.sha256})
    body=json.dumps({'deps':items}, sort_keys=True, separators=(',',':')).encode()
    return {'format':'nova-lock/0.1','deps':items,'lock_sha256':hashlib.sha256(body).hexdigest()}
