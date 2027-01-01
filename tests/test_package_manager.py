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

if __name__=='__main__': unittest.main()
