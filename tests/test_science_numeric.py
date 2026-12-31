import unittest
from unittest.mock import patch

from nova import numeric, tensor
from nova.core import DEFAULT_LIMITS
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.signal import fir_filter, moving_average
from nova.units import Dimension, Measurement, Quantity, cm, m, s


class DeterministicSignalTests(unittest.TestCase):
    def test_fir_full_same_and_valid_boundaries(self):
        samples = [1.0, 2.0, 3.0, 4.0]
        coefficients = [1.0, 1.0]
        self.assertEqual(fir_filter(samples, coefficients, mode="full"), (1.0, 3.0, 5.0, 7.0, 4.0))
        self.assertEqual(fir_filter(samples, coefficients, mode="same"), (1.0, 3.0, 5.0, 7.0))
        self.assertEqual(fir_filter(samples, coefficients, mode="valid"), (3.0, 5.0, 7.0))

    def test_fir_uses_exact_binary_rational_accumulation_and_is_repeatable(self):
        samples = [0.1, 0.2, 0.3]
        coefficients = [0.25, 0.5]
        first = fir_filter(samples, coefficients, mode="full")
        second = fir_filter(samples, coefficients, mode="full")
        self.assertEqual(first, second)
        self.assertEqual(len(first), 4)

    def test_fir_rejects_nonfinite_and_boolean_inputs(self):
        for samples, coeffs in (
            ([1.0, float("nan")], [1.0]),
            ([1.0], [float("inf")]),
            ([True], [1.0]),
        ):
            with self.subTest(samples=samples, coeffs=coeffs), self.assertRaises(NovaError):
                fir_filter(samples, coeffs)

    def test_fir_bounds_work_and_rejects_unknown_boundary_modes(self):
        with patch("nova.signal.MAX_FIR_WORK", 4):
            with self.assertRaises(NovaError) as caught:
                fir_filter([1.0, 2.0, 3.0], [1.0, 1.0])
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)
        with self.assertRaises(NovaError):
            fir_filter([1.0], [1.0], mode="circular")

    def test_fir_rejects_unrepresentable_output(self):
        with self.assertRaises(NovaError):
            fir_filter([1e308], [2.0])
        with self.assertRaises(NovaError):
            fir_filter([1e-300], [1e-100])

    def test_moving_average_uses_explicit_same_boundary_convention(self):
        self.assertEqual(moving_average([1.0, 3.0, 5.0, 7.0], 2), (0.5, 2.0, 4.0, 6.0))
        self.assertEqual(moving_average([1.0, 3.0, 5.0], 2, mode="valid"), (2.0, 4.0))


class ScientificLayerIntegrationTests(unittest.TestCase):
    def test_units_and_uncertainty_remain_library_values(self):
        distance = Quantity(1.0, m) + Quantity(25.0, cm)
        self.assertAlmostEqual(distance.value, 1.25)
        self.assertEqual(distance.unit, m)
        measured = Measurement(10.0, 0.1, m) + Measurement(20.0, 0.2, cm)
        self.assertAlmostEqual(measured.value, 10.2)
        self.assertGreater(measured.uncertainty, 0.1)
        with self.assertRaises(NovaError):
            Quantity(1.0, m) + Quantity(1.0, s)

    def test_tensor_descriptor_remains_strict_and_bounded(self):
        descriptor = {
            "format": tensor.TENSOR_FORMAT,
            "dtype": "f64",
            "shape": [2, 2],
            "data": [1.0, 2.0, 3.0, 4.0],
            "order": "row-major",
        }
        self.assertEqual(tensor.validate_descriptor(descriptor), descriptor)
        bad = dict(descriptor)
        bad["shape"] = [3, 2]
        with self.assertRaises(NovaError):
            tensor.validate_descriptor(bad)

    def test_linear_algebra_stays_on_the_numeric_reference_surface(self):
        result = numeric.evaluate(
            "core.f64m.matmul",
            ([1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0], 2, 2, 2),
            "science integration",
            DEFAULT_LIMITS,
        )
        self.assertEqual(result, (19.0, 22.0, 43.0, 50.0))


if __name__ == "__main__":
    unittest.main()


class LinearAlgebraHelpersTests(unittest.TestCase):
    def test_identity_trace_scale_add(self):
        eye = numeric.matrix_identity(3, 't', DEFAULT_LIMITS)
        self.assertEqual(eye, (1.0,0.0,0.0, 0.0,1.0,0.0, 0.0,0.0,1.0))
        self.assertEqual(numeric.matrix_trace(eye, 3, 't', DEFAULT_LIMITS), 3.0)
        self.assertEqual(numeric.matrix_scale((1.0,2.0,3.0,4.0), 0.5, 2, 2, 't', DEFAULT_LIMITS), (0.5,1.0,1.5,2.0))
        self.assertEqual(numeric.matrix_add((1.0,2.0,3.0,4.0), (5.0,6.0,7.0,8.0), 2, 2, 't', DEFAULT_LIMITS), (6.0,8.0,10.0,12.0))

    def test_solve_linear_system(self):
        # 2x + y = 5, x + 3y = 10 => x=1, y=3
        x = numeric.solve_linear_system((2.0,1.0,1.0,3.0), (5.0,10.0), 2, 't', DEFAULT_LIMITS)
        self.assertEqual(x, (1.0,3.0))

    def test_solve_singular_rejected(self):
        with self.assertRaises(NovaError):
            numeric.solve_linear_system((1.0,2.0,2.0,4.0), (1.0,2.0), 2, 't', DEFAULT_LIMITS)
