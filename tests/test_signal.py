import unittest

from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.signal import fir_filter, moving_average


class FIRFilterTests(unittest.TestCase):
    def test_full_same_and_valid_boundary_modes(self):
        samples = (1, 2, 3)
        coefficients = (1, 1)
        self.assertEqual(fir_filter(samples, coefficients, mode="full"),
                         (1.0, 3.0, 5.0, 3.0))
        self.assertEqual(fir_filter(samples, coefficients, mode="same"),
                         (1.0, 3.0, 5.0))
        self.assertEqual(fir_filter(samples, coefficients, mode="valid"),
                         (3.0, 5.0))

    def test_valid_mode_returns_empty_when_kernel_exceeds_signal(self):
        self.assertEqual(fir_filter((2,), (1, 2), mode="valid"), ())

    def test_exact_binary_rational_accumulation_preserves_cancellation(self):
        result = fir_filter((1e16, 1.0, -1e16), (1.0, 1.0, 1.0), mode="full")
        self.assertEqual(result[2], 1.0)

    def test_moving_average_uses_same_boundary_contract(self):
        self.assertEqual(moving_average((2, 4, 6), 2), (1.0, 3.0, 5.0))

    def test_invalid_mode_and_empty_inputs_are_rejected(self):
        for call in (
            lambda: fir_filter((1,), (1,), mode="wrap"),
            lambda: fir_filter((), (1,)),
            lambda: fir_filter((1,), ()),
        ):
            with self.subTest(call=call), self.assertRaises(NovaError):
                call()

    def test_boolean_and_non_finite_values_are_rejected(self):
        for value in (True, float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(NovaError):
                fir_filter((value,), (1,))

    def test_invalid_iterables_and_moving_average_windows_are_rejected(self):
        with self.assertRaises(NovaError):
            fir_filter(iter((1, 2)), (1,))
        for window in (0, -1, True, 1.5):
            with self.subTest(window=window), self.assertRaises(NovaError):
                moving_average((1, 2), window)

    def test_work_limit_fails_closed_with_resource_error(self):
        with self.assertRaises(NovaError) as caught:
            fir_filter((1.0,) * 2001, (1.0,) * 1000)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)


if __name__ == "__main__":
    unittest.main()
