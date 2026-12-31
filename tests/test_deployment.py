import unittest
from nova.deployment import DeployArtifact, sign_manifest

class DeployTests(unittest.TestCase):
    def test_manifest(self):
        m=sign_manifest([DeployArtifact('app','dist/app.bin','0'*64)], 'ci')
        self.assertEqual(len(m['manifest_sha256']),64)
        self.assertEqual(m['signer'],'ci')
    def test_bad(self):
        with self.assertRaises(ValueError):
            sign_manifest([DeployArtifact('a','b','bad')], 'ci')
if __name__=='__main__': unittest.main()
