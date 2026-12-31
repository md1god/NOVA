import unittest
from nova.supply_chain import Dependency, make_lock

class SupplyChainTests(unittest.TestCase):
    def test_lock_deterministic(self):
        deps=[Dependency('b','1.0','1'*64), Dependency('a','0.1','0'*64)]
        a=make_lock(deps); b=make_lock(list(reversed(deps)))
        self.assertEqual(a,b)
        self.assertEqual(len(a['lock_sha256']),64)
        self.assertEqual([d['name'] for d in a['deps']], ['a','b'])
    def test_bad_hash(self):
        with self.assertRaises(ValueError): make_lock([Dependency('a','1','bad')])
if __name__=='__main__': unittest.main()
