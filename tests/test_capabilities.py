import unittest
from nova.capabilities import CapabilityGrant

class CapabilityTests(unittest.TestCase):
    def test_allows_scoped(self):
        g=CapabilityGrant('f','File.Read','/tmp/data')
        self.assertTrue(g.allows(kind='File.Read', scope='/tmp/data'))
        self.assertFalse(g.allows(kind='File.Read', scope='/etc'))

    def test_expiry(self):
        g=CapabilityGrant('f','File.Read','/tmp/data', expires_ms=100)
        self.assertTrue(g.allows(kind='File.Read', scope='/tmp/data', now_ms=100))
        self.assertFalse(g.allows(kind='File.Read', scope='/tmp/data', now_ms=101))

    def test_attenuate_cannot_widen(self):
        g=CapabilityGrant('f','File.Read','/tmp/data', expires_ms=100)
        g2=g.attenuate(expires_ms=50)
        self.assertTrue(g2.attenuated)
        with self.assertRaises(ValueError): g.attenuate(scope='/')
        with self.assertRaises(ValueError): g.attenuate(expires_ms=200)

if __name__=='__main__': unittest.main()
