import unittest
from nova.app_manifest import AppManifest

class AppManifestTests(unittest.TestCase):
    def test_validate(self):
        m = AppManifest("demo","1.0.0",("network","filesystem.read"), signed=False, update_url="https://example.invalid/app.json")
        m.validate()
        self.assertEqual(m.to_dict()["name"], "demo")
    def test_bad_permission(self):
        with self.assertRaises(ValueError):
            AppManifest("demo","1.0.0",("root",)).validate()

if __name__=='__main__': unittest.main()
