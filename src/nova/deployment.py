from __future__ import annotations
import hashlib, json
from dataclasses import dataclass

@dataclass(frozen=True)
class DeployArtifact:
    name: str
    path: str
    sha256: str

    def validate(self):
        if not self.name or not self.path: raise ValueError('name/path required')
        if len(self.sha256) != 64: raise ValueError('sha256 required')


def sign_manifest(artifacts: list[DeployArtifact], signer: str) -> dict:
    if not signer: raise ValueError('signer required')
    items=[{'name':a.name,'path':a.path,'sha256':a.sha256} for a in artifacts]
    for a in artifacts: a.validate()
    body=json.dumps({'signer':signer,'artifacts':items}, sort_keys=True, separators=(',',':')).encode()
    return {'signer': signer, 'artifacts': items, 'manifest_sha256': hashlib.sha256(body).hexdigest()}
