import unittest
from nova.app_policy import PermissionPolicy, AccessibilityReport, UpdateManifest

class AppPolicyTests(unittest.TestCase):
    def test_permissions(self):
        p=PermissionPolicy()
        self.assertFalse(p.check('network'))
        p.grant('network')
        self.assertTrue(p.check('network'))
        with self.assertRaises(ValueError):
            p.grant('unknown')
    def test_accessibility(self):
        self.assertTrue(AccessibilityReport(True,True,True).ok())
        self.assertFalse(AccessibilityReport(True,False,True).ok())
    def test_update_manifest(self):
        m=UpdateManifest('app','1.0.0','https://example.invalid/app','0'*64)
        m.validate()
        with self.assertRaises(ValueError):
            UpdateManifest('app','1.0.0','https://example.invalid/app','short').validate()
if __name__=='__main__': unittest.main()
