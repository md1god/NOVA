import os, tempfile, unittest
from nova.packages import PackageManifest, reproducible_build, ContentAddressedStore, OfflineCache, LocalRegistry

class PkgTests(unittest.TestCase):
    def test_manifest(self):
        m=PackageManifest('hello','0.1.0',('core',))
        m.validate(); self.assertEqual(len(m.digest()),64)

    def test_bad(self):
        with self.assertRaises(ValueError): PackageManifest('','1',()).validate()

    def test_lockfile_deterministic(self):
        m=PackageManifest('app','1.0.0',('zlib@1.2.3','alib@0.1.0'))
        a=m.lock(); b=m.lock()
        self.assertEqual(a,b)
        self.assertEqual(a['format'],'nova-pkg-lock/0.1')
        self.assertEqual([d['name'] for d in a['deps']], ['alib','zlib'])
        self.assertEqual(len(a['lock_sha256']),64)

    def test_reproducible_build(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,'hello.txt')
            with open(p,'wb') as f: f.write(b'hello')
            m=PackageManifest('app','1.0.0',('dep@1.0.0',))
            a=reproducible_build(m,[p])
            b=reproducible_build(m,[p])
            self.assertEqual(a['build_sha256'], b['build_sha256'])
            self.assertEqual(a['files'][0]['bytes'], 5)

    def test_content_addressed_store_and_offline_cache(self):
        with tempfile.TemporaryDirectory() as d:
            store = ContentAddressedStore(os.path.join(d,'cas'))
            digest = store.put(b'data')
            self.assertTrue(store.has(digest))
            self.assertEqual(store.get(digest), b'data')
            cache = OfflineCache(os.path.join(d,'cache'))
            d2 = cache.put(b'data')
            self.assertEqual(d2, digest)
            self.assertEqual(cache.get(d2), b'data')

    def test_local_registry_publish_resolve(self):
        with tempfile.TemporaryDirectory() as d:
            reg = LocalRegistry(d)
            m=PackageManifest('hello','0.1.0',('core@1.0.0',))
            pub = reg.publish(m)
            self.assertEqual(pub['name'],'hello')
            resolved = reg.resolve('hello','0.1.0')
            self.assertEqual(resolved['manifest']['name'],'hello')
            self.assertEqual(resolved['lock']['format'],'nova-pkg-lock/0.1')
            with self.assertRaises(KeyError):
                reg.resolve('hello','9.9.9')

    def test_registry_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            reg = LocalRegistry(d)
            bad = PackageManifest('../escaped','1.0.0',())
            with self.assertRaises(ValueError):
                reg.publish(bad)
            with self.assertRaises(ValueError):
                reg.resolve('../escaped','1.0.0')

    def test_store_get_rejects_tampered_blob(self):
        with tempfile.TemporaryDirectory() as d:
            store = ContentAddressedStore(os.path.join(d,'cas'))
            digest = store.put(b'data')
            # tamper
            p = os.path.join(d,'cas', digest)
            with open(p,'wb') as f: f.write(b'tampered')
            with self.assertRaises(ValueError):
                store.get(digest)
            with self.assertRaises(ValueError):
                store.get('../bad')

    def test_republish_same_version_different_content_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            reg = LocalRegistry(d)
            m1=PackageManifest('hello','0.1.0',('a@1.0.0',))
            m2=PackageManifest('hello','0.1.0',('b@1.0.0',))
            reg.publish(m1)
            with self.assertRaises(ValueError):
                reg.publish(m2)

    def test_cli_publish_resolve(self):
        import json, subprocess, sys, os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            manifest = os.path.join(d, 'manifest.json')
            with open(manifest,'w',encoding='utf-8') as f:
                json.dump({'name':'hello','version':'0.1.0','deps':['core@1.0.0']}, f)
            regdir = os.path.join(d, 'reg')
            env = os.environ.copy()
            env['PYTHONPATH'] = str(Path(__file__).resolve().parents[1] / 'src')
            cmd = [sys.executable, str(Path(__file__).resolve().parents[1] / 'tools' / 'nova_pkg.py'), manifest, 'publish', '--registry', regdir]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            self.assertEqual(out['name'], 'hello')
            cmd2 = [sys.executable, str(Path(__file__).resolve().parents[1] / 'tools' / 'nova_pkg.py'), manifest, 'resolve', '--registry', regdir, '--name', 'hello', '--version', '0.1.0']
            r2 = subprocess.run(cmd2, capture_output=True, text=True, env=env)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            out2 = json.loads(r2.stdout)
            self.assertEqual(out2['manifest']['name'], 'hello')

    def test_resolve_rejects_tampered_payload_name_version(self):
        import hashlib, json, tempfile
        from pathlib import Path
        from nova.packages import LocalRegistry, PackageManifest
        with tempfile.TemporaryDirectory() as d:
            reg = LocalRegistry(Path(d))
            m = PackageManifest("demo","1.0.0",[])
            reg.publish(m)
            meta = Path(d)/"manifests"/"demo"/"1.0.0.json"
            info = json.loads(meta.read_text())
            bad = json.dumps({"manifest":{"name":"evil","version":"9.9.9","deps":[]},"lock":{"bad":True}}, sort_keys=True, separators=(",",":")).encode()
            bad_digest = hashlib.sha256(bad).hexdigest()
            (Path(d)/"cache"/bad_digest).write_bytes(bad)
            info["digest"] = bad_digest
            meta.write_text(json.dumps(info))
            with self.assertRaisesRegex(ValueError, "name/version mismatch"):
                reg.resolve("demo","1.0.0")

if __name__=='__main__': unittest.main()
