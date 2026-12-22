import unittest

from nova.errors import NovaError
from nova.numeric import split_part


class SplitTests(unittest.TestCase):
    def test_partition_is_complete_and_disjoint(self):
        x = [float(i) for i in range(50)]
        d = split_part(x, 30, 5, False, "t")
        h = split_part(x, 30, 5, True, "t")
        self.assertEqual(len(h), 15)
        self.assertEqual(sorted(d + h), x)
        self.assertEqual(list(d), sorted(d))  # original order kept

    def test_deterministic_and_seed_dependent(self):
        x = [float(i) for i in range(50)]
        self.assertEqual(split_part(x, 30, 5, True, "t"), split_part(x, 30, 5, True, "t"))
        self.assertNotEqual(split_part(x, 30, 5, True, "t"), split_part(x, 30, 6, True, "t"))

    def test_equal_length_arrays_split_alike(self):
        x = [float(i) for i in range(40)]
        y = [v * 10 for v in x]
        self.assertEqual([v * 10 for v in split_part(x, 25, 9, True, "t")],
                         list(split_part(y, 25, 9, True, "t")))

    def test_bad_arguments_fail(self):
        for pct, n in ((0, 10), (100, 10), (10, 5), (50, 1)):
            with self.assertRaises(NovaError):
                split_part([1.0] * n, pct, 1, True, "t")


if __name__ == "__main__":
    unittest.main()
