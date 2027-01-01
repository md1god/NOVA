from __future__ import annotations
import hashlib, json
from dataclasses import dataclass
from pathlib import Path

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

    def lock(self) -> dict:
        self.validate()
        deps = []
        for d in sorted(self.deps):
            if '@' in d:
                name, version = d.split('@', 1)
            else:
                name, version = d, 'unspecified'
            deps.append({'name': name, 'version': version})
        body = {'format':'nova-pkg-lock/0.1','name':self.name,'version':self.version,'deps':deps}
        canon = json.dumps(body, sort_keys=True, separators=(',',':')).encode()
        body['lock_sha256'] = hashlib.sha256(canon).hexdigest()
        return body


def reproducible_build(manifest: PackageManifest, sources: list[str]) -> dict:
    manifest.validate()
    files = []
    for p in sorted(sources):
        data = Path(p).read_bytes()
        files.append({'path': Path(p).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    lock = manifest.lock()
    out = {
        'format': 'nova-build/0.1',
        'manifest_digest': manifest.digest(),
        'lock_sha256': lock['lock_sha256'],
        'files': files,
    }
    canon = json.dumps(out, sort_keys=True, separators=(',',':')).encode()
    out['build_sha256'] = hashlib.sha256(canon).hexdigest()
    return out


class ContentAddressedStore:
    """Local content-addressed storage (sha256 keyed)."""
    def __init__(self, root: str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes) -> str:
        digest = hashlib.sha256(data).hexdigest()
        p = self.root / digest
        if not p.exists():
            p.write_bytes(data)
        return digest

    def get(self, digest: str) -> bytes:
        p = self.root / digest
        if not p.exists():
            raise KeyError(digest)
        return p.read_bytes()

    def has(self, digest: str) -> bool:
        return (self.root / digest).exists()


class OfflineCache(ContentAddressedStore):
    """Offline cache backed by content-addressed storage."""


class LocalRegistry:
    """Minimal local package registry with offline cache."""
    def __init__(self, root: str):
        self.root = Path(root)
        self.manifests = self.root / 'manifests'
        self.cache = OfflineCache(str(self.root / 'cache'))
        self.manifests.mkdir(parents=True, exist_ok=True)

    def publish(self, manifest: PackageManifest) -> dict:
        manifest.validate()
        lock = manifest.lock()
        payload = json.dumps({'manifest': {'name':manifest.name,'version':manifest.version,'deps':list(manifest.deps)}, 'lock': lock}, sort_keys=True, separators=(',',':')).encode()
        digest = self.cache.put(payload)
        name_dir = self.manifests / manifest.name
        name_dir.mkdir(parents=True, exist_ok=True)
        (name_dir / f'{manifest.version}.json').write_text(json.dumps({'digest': digest, 'name': manifest.name, 'version': manifest.version}, sort_keys=True), encoding='utf-8')
        return {'name': manifest.name, 'version': manifest.version, 'digest': digest}

    def resolve(self, name: str, version: str) -> dict:
        meta = self.manifests / name / f'{version}.json'
        if not meta.exists():
            raise KeyError(f'{name}@{version}')
        info = json.loads(meta.read_text(encoding='utf-8'))
        payload = self.cache.get(info['digest'])
        return json.loads(payload.decode('utf-8'))
