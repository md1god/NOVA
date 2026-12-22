import unittest

from nova.errors import NovaError
from nova.numeric import confirm_bh


class ConfirmTests(unittest.TestCase):
    def test_opposite_sign_is_not_confirmed(self):
        self.assertEqual(confirm_bh([0.0001], [1.0], [0.0001], [-1.0], 0.05, "t"), (0.0,))

    def test_bonferroni_over_selection(self):
        # 3 selected: holdout p must be <= 0.05/3 ~ 0.0167.
        pd, e = [0.0001, 0.0002, 0.0003], [1.0, 1.0, 1.0]
        self.assertEqual(confirm_bh(pd, e, [0.016, 0.017, 0.5], e, 0.05, "t"), (1.0, 0.0, 0.0))

    def test_nothing_selected_confirms_nothing(self):
        self.assertEqual(confirm_bh([0.9, 0.8], [1.0, 1.0], [0.0, 0.0], [1.0, 1.0], 0.05, "t"), (0.0, 0.0))

    def test_zero_effect_never_confirms(self):
        self.assertEqual(confirm_bh([0.0001], [0.0], [0.0001], [0.0], 0.05, "t"), (0.0,))

    def test_bad_inputs(self):
        with self.assertRaises(NovaError):
            confirm_bh([0.1], [1.0], [1.5], [1.0], 0.05, "t")
        with self.assertRaises(NovaError):
            confirm_bh([0.1], [1.0], [0.1], [1.0], 1.0, "t")


if __name__ == "__main__":
    unittest.main()
