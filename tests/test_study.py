import unittest
from nova.study import leakage_check, negative_result, power_two_proportion, replication_check

class StudyTests(unittest.TestCase):
    def test_power_two_proportion(self):
        # reference: large effect, n=100, alpha=0.05 => high power
        p = power_two_proportion(0.2, 0.6, 100, 0.05)
        self.assertGreater(p, 0.99)
        low = power_two_proportion(0.5, 0.51, 100, 0.05)
        self.assertLess(low, 0.1)

    def test_leakage_check(self):
        ok = leakage_check(["a","b"],["c"])
        self.assertTrue(ok["ok"])
        bad = leakage_check(["a","b"],["b","c"])
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["overlap"],["b"])

    def test_replication_and_negative(self):
        r = replication_check(0.3, 0.2)
        self.assertTrue(r.replicated)
        r2 = replication_check(0.3, -0.1)
        self.assertFalse(r2.replicated)
        n = negative_result(0.01, 0.4)
        self.assertEqual(n["status"], "negative")
        self.assertTrue(n["reportable"])

if __name__=='__main__': unittest.main()
