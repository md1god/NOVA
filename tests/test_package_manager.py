import os, tempfile, unittest
from nova.packages import PackageManifest, reproducible_build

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

if __name__=='__main__': unittest.main()
