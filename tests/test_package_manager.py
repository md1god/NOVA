import unittest
from nova.packages import PackageManifest
class PkgTests(unittest.TestCase):
    def test_manifest(self):
        m=PackageManifest('hello','0.1.0',('core',))
        m.validate(); self.assertEqual(len(m.digest()),64)
    def test_bad(self):
        with self.assertRaises(ValueError): PackageManifest('','1',()).validate()
if __name__=='__main__': unittest.main()
