import unittest
from nova.smt import check_i32_add_no_overflow, check_bool_not_involution, provenance

class SmtSliceTests(unittest.TestCase):
    def test_provenance_present(self):
        p = provenance()
        self.assertTrue(p.solver)
        self.assertTrue(p.version)
        self.assertIn(p.mode, ('z3','builtin-bounded'))

    def test_i32_add_overflow_counterexample_found(self):
        r = check_i32_add_no_overflow()
        self.assertEqual(r.status, 'sat')
        self.assertIsNotNone(r.model)
        a,b = r.model['a'], r.model['b']
        s=a+b
        self.assertTrue(s < -(2**31) or s > 2**31-1)
        self.assertTrue(r.provenance.solver)

    def test_bool_not_involution_no_counterexample(self):
        r = check_bool_not_involution()
        self.assertEqual(r.status, 'unsat')
        self.assertIsNone(r.model)

if __name__=='__main__': unittest.main()
