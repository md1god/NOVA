from __future__ import annotations
import hashlib, json
from dataclasses import dataclass
from pathlib import Path

from nova.errors import NovaError

def _safe_segment(value: str, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f'bad {label}')
    if value in {'.', '..'} or '/' in value or '\\' in value:
        raise ValueError(f'bad {label}')
    allowed = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-'
    if any(ch not in allowed for ch in value):
        raise ValueError(f'bad {label}')
    return value


def _safe_digest(value: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError('bad digest')
    allowed = '0123456789abcdef'
    if any(ch not in allowed for ch in value.lower()):
        raise ValueError('bad digest')
    return value.lower()


@dataclass(frozen=True)
class PackageManifest:
    name: str
    version: str
    deps: tuple[str, ...]

    def validate(self):
        _safe_segment(self.name, 'name')
        _safe_segment(self.version, 'version')
        for d in self.deps:
            if not isinstance(d, str) or not d or ' ' in d or '/' in d or '\\' in d:
                raise ValueError('bad dep')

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

    def _path(self, digest: str) -> Path:
        d = _safe_digest(digest)
        return self.root / d

    def put(self, data: bytes) -> str:
        digest = hashlib.sha256(data).hexdigest()
        p = self._path(digest)
        if p.exists():
            existing = p.read_bytes()
            if hashlib.sha256(existing).hexdigest() != digest:
                # repair corrupted/mismatched blob
                p.write_bytes(data)
        else:
            p.write_bytes(data)
        return digest

    def get(self, digest: str) -> bytes:
        p = self._path(digest)
        if not p.exists():
            raise KeyError(digest)
        data = p.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != _safe_digest(digest):
            raise ValueError('content-addressed digest mismatch')
        return data

    def has(self, digest: str) -> bool:
        return self._path(digest).exists()


class OfflineCache(ContentAddressedStore):
    """Offline cache backed by content-addressed storage."""


class LocalRegistry:
    """Minimal local package registry with offline cache."""
    def __init__(self, root: str):
        self.root = Path(root)
        self.manifests = self.root / 'manifests'
        self.cache = OfflineCache(str(self.root / 'cache'))
        self.manifests.mkdir(parents=True, exist_ok=True)

    def _meta_path(self, name: str, version: str) -> Path:
        n = _safe_segment(name, 'name')
        v = _safe_segment(version, 'version')
        return self.manifests / n / f'{v}.json'

    def publish(self, manifest: PackageManifest) -> dict:
        manifest.validate()
        lock = manifest.lock()
        payload = json.dumps({'manifest': {'name':manifest.name,'version':manifest.version,'deps':list(manifest.deps)}, 'lock': lock}, sort_keys=True, separators=(',',':')).encode()
        digest = self.cache.put(payload)
        meta = self._meta_path(manifest.name, manifest.version)
        if meta.exists():
            existing = json.loads(meta.read_text(encoding='utf-8'))
            if not isinstance(existing, dict):
                raise NovaError('registry metadata must be a JSON object')
            if existing.get('digest') != digest:
                raise ValueError('cannot republish different content for same name@version')
            return {'name': manifest.name, 'version': manifest.version, 'digest': digest}
        meta.parent.mkdir(parents=True, exist_ok=True)
        meta.write_text(json.dumps({'digest': digest, 'name': manifest.name, 'version': manifest.version}, sort_keys=True), encoding='utf-8')
        return {'name': manifest.name, 'version': manifest.version, 'digest': digest}

    def resolve(self, name: str, version: str) -> dict:
        meta = self._meta_path(name, version)
        if not meta.exists():
            raise KeyError(f'{name}@{version}')
        info = json.loads(meta.read_text(encoding='utf-8'))
        if not isinstance(info, dict):
            raise NovaError('registry metadata must be a JSON object')
        if info.get('name') != name or info.get('version') != version:
            raise ValueError('registry metadata name/version mismatch')
        digest = info.get('digest')
        if not isinstance(digest, str):
            raise ValueError('registry metadata digest missing')
        payload = self.cache.get(digest)
        data = json.loads(payload.decode('utf-8'))
        if not isinstance(data, dict):
            raise NovaError('package payload must be a JSON object')
        manifest = data.get('manifest')
        if not isinstance(manifest, dict):
            raise ValueError('package payload manifest missing')
        if manifest.get('name') != name or manifest.get('version') != version:
            raise ValueError('package payload name/version mismatch')
        return data
