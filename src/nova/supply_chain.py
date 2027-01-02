from __future__ import annotations
import hashlib, hmac, json
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Dependency:
    name: str
    version: str
    sha256: str
    license: str = 'NOASSERTION'

    def validate(self):
        if not self.name: raise ValueError('name required')
        if not self.version: raise ValueError('version required')
        if not isinstance(self.sha256, str) or len(self.sha256) != 64 or any(c not in '0123456789abcdefABCDEF' for c in self.sha256):
            raise ValueError('sha256 required')
        if not isinstance(self.license, str) or not self.license:
            raise ValueError('license required')


def make_lock(deps: list[Dependency]) -> dict:
    items=[]
    for d in sorted(deps, key=lambda x:(x.name,x.version,x.sha256)):
        d.validate(); items.append({'name':d.name,'version':d.version,'sha256':d.sha256,'license':d.license})
    body=json.dumps({'deps':items}, sort_keys=True, separators=(',',':')).encode()
    return {'format':'nova-lock/0.1','deps':items,'lock_sha256':hashlib.sha256(body).hexdigest()}


def make_sbom(deps: list[Dependency], *, name: str, version: str, license: str = 'NOASSERTION', licenses: list[str] | None = None, vulnerability_advisories: list[dict] | None = None) -> dict:
    lock = make_lock(deps)
    components = [{'name':d['name'],'version':d['version'],'sha256':d['sha256'],'license':d.get('license','NOASSERTION'),'type':'library'} for d in lock['deps']]
    sbom = {
        'format': 'nova-sbom/0.1',
        'name': name,
        'version': version,
        'license': license,
        'licenses': sorted(licenses or [license]),
        'components': components,
        'vulnerability_advisories': vulnerability_advisories or [],
        'lock_sha256': lock['lock_sha256'],
    }
    body = json.dumps(sbom, sort_keys=True, separators=(',',':')).encode()
    sbom['sbom_sha256'] = hashlib.sha256(body).hexdigest()
    return sbom


def provenance(lock: dict, *, builder: str, source: str) -> dict:
    if lock.get('format') != 'nova-lock/0.1':
        raise ValueError('unsupported lock format')
    lock_sha256 = artifact_digest(lock)
    deps = lock.get('deps')
    if not isinstance(deps, list):
        raise ValueError('lock deps must be a list')
    prov = {
        'format': 'nova-provenance/0.1',
        'builder': builder,
        'source': source,
        'lock_sha256': lock_sha256,
        'deps': deps,
    }
    body = json.dumps(prov, sort_keys=True, separators=(',',':')).encode()
    prov['provenance_sha256'] = hashlib.sha256(body).hexdigest()
    return prov


_DIGEST_FIELDS = {
    'nova-lock/0.1': 'lock_sha256',
    'nova-sbom/0.1': 'sbom_sha256',
    'nova-provenance/0.1': 'provenance_sha256',
}


def artifact_digest(artifact: dict) -> str:
    """Recompute the digest of a lock/SBOM/provenance document from its content.

    The stored digest field is never trusted on its own: any edit to the
    document that it does not match is rejected.
    """
    if not isinstance(artifact, dict) or artifact.get('format') not in _DIGEST_FIELDS:
        raise ValueError('unsupported artifact format')
    name = _DIGEST_FIELDS[artifact['format']]
    if artifact['format'] == 'nova-lock/0.1':
        if set(artifact) != {'format', 'deps', name}:
            raise ValueError('unexpected lock fields')
        body = {'deps': artifact['deps']}
    else:
        body = {k: v for k, v in artifact.items() if k != name}
    encoded = json.dumps(body, sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    if artifact.get(name) != digest:
        raise ValueError(f'{name} does not match the document content')
    return digest


def sign_digest(digest_hex: str, key: bytes, *, key_id: str = 'default') -> dict:
    if not isinstance(key, (bytes, bytearray)) or not key:
        raise ValueError('key required')
    if not isinstance(digest_hex, str) or len(digest_hex) != 64 or any(c not in '0123456789abcdefABCDEF' for c in digest_hex):
        raise ValueError('digest must be sha256 hex')
    mac = hmac.new(bytes(key), digest_hex.encode(), hashlib.sha256).hexdigest()
    return {'format':'nova-sig/0.1','alg':'hmac-sha256','key_id':key_id,'digest':digest_hex,'sig':mac}


def verify_signature(sig: dict, key: bytes) -> bool:
    if sig.get('format') != 'nova-sig/0.1' or sig.get('alg') != 'hmac-sha256':
        raise ValueError('unsupported signature format')
    expected = sign_digest(sig['digest'], key, key_id=sig.get('key_id','default'))
    return hmac.compare_digest(expected['sig'], sig.get('sig',''))


@dataclass
class TrustPolicy:
    trusted_keys: dict[str, bytes] = field(default_factory=dict)

    def verify(self, sig: dict) -> bool:
        key_id = sig.get('key_id')
        if key_id not in self.trusted_keys:
            return False
        return verify_signature(sig, self.trusted_keys[key_id])
