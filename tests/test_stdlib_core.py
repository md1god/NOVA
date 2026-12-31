import unittest

from nova.stdlib.mathlib import abs_i64, clamp_i64, gcd_i64
from nova.stdlib.strings import is_ascii, trim_ascii
from nova.stdlib.collections import stable_unique


class StdlibCoreTests(unittest.TestCase):
    def test_math(self):
        self.assertEqual(abs_i64(-5), 5)
        self.assertEqual(clamp_i64(10, 0, 3), 3)
        self.assertEqual(gcd_i64(54, 24), 6)

    def test_strings(self):
        self.assertTrue(is_ascii('abc'))
        self.assertFalse(is_ascii('é'))
        self.assertEqual(trim_ascii('  hi \n'), 'hi')

    def test_collections(self):
        self.assertEqual(stable_unique([1,2,1,3,2]), [1,2,3])


if __name__ == '__main__':
    unittest.main()
