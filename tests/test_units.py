import pickle
import unittest

from nova.core import NovaError
from nova.errors import ErrorCategory, ErrorCode
from nova.units import (
    A,
    Dimension,
    Hz,
    J,
    K,
    Measurement,
    N,
    Pa,
    Quantity,
    Uncertainty,
    Unit,
    W,
    UNC_OPS,
    UNIT_OPS,
    cm,
    evaluate,
    ft,
    g,
    hour,
    inch,
    kg,
    km,
    lb,
    m,
    mi,
    minute,
    mm,
    mol,
    ms,
    s,
    yd,
)


class DimensionTests(unittest.TestCase):
    def test_dimensionless_and_equality(self):
        self.assertTrue(Dimension().is_dimensionless())
        self.assertEqual(Dimension({"length": 1}), Dimension({"length": 1, "time": 0}))
        self.assertNotEqual(Dimension({"length": 1}), Dimension({"time": 1}))

    def test_multiply_and_divide(self):
        velocity = Dimension({"length": 1}) / Dimension({"time": 1})
        self.assertEqual(velocity, Dimension({"length": 1, "time": -1}))
        area = Dimension({"length": 1}) * Dimension({"length": 1})
        self.assertEqual(area, Dimension({"length": 2}))

    def test_power_and_consistency(self):
        self.assertEqual(Dimension({"length": 1}) ** 3, Dimension({"length": 3}))
        self.assertTrue(Dimension({"mass": 1}).is_consistent_with(Dimension({"mass": 1})))
        self.assertFalse(Dimension({"mass": 1}).is_consistent_with(Dimension({"length": 1})))

    def test_invalid_dimension_name_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Dimension({"speed": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)

    def test_internal_exponents_are_read_only_and_hash_stable(self):
        dimension = Dimension({"length": 1})
        original_hash = hash(dimension)
        with self.assertRaises(TypeError):
            dimension._exponents["length"] = 2
        self.assertEqual(dimension, Dimension({"length": 1}))
        self.assertEqual(hash(dimension), original_hash)

    def test_immutable_values_reject_attribute_deletion(self):
        values = (
            (Dimension({"length": 1}), "_exponents"),
            (Quantity(1.0, m), "value"),
            (Measurement(1.0, 0.1, m), "value"),
        )
        for value, attribute in values:
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaisesRegex(AttributeError, "is immutable"):
                    delattr(value, attribute)

    def test_immutable_dimension_values_remain_pickleable(self):
        dimension = Dimension({"length": 1, "time": -1})
        unit = Unit("m/s", dimension, 1.0)
        quantity = Quantity(3.5, unit)
        measurement = Measurement(3.5, 0.1, unit)

        self.assertEqual(pickle.loads(pickle.dumps(dimension)), dimension)
        self.assertEqual(pickle.loads(pickle.dumps(unit)), unit)
        self.assertEqual(pickle.loads(pickle.dumps(quantity)), quantity)
        restored = pickle.loads(pickle.dumps(measurement))
        self.assertEqual((restored.value, restored.uncertainty, restored.unit),
                         (measurement.value, measurement.uncertainty, measurement.unit))


class UnitConversionTests(unittest.TestCase):
    def test_length_conversion(self):
        self.assertAlmostEqual(m.convert(1.0, km), 0.001)
        self.assertAlmostEqual(km.convert(1.5, m), 1500.0)
        self.assertAlmostEqual(cm.convert(250.0, m), 2.5)

    def test_time_and_mass_conversion(self):
        self.assertAlmostEqual(hour.convert(2.0, minute), 120.0)
        self.assertAlmostEqual(ms.convert(1500.0, s), 1.5)
        self.assertAlmostEqual(kg.convert(2.0, g), 2000.0)
        self.assertAlmostEqual(lb.convert(1.0, kg), 0.45359237)

    def test_imperial_length_conversion(self):
        self.assertAlmostEqual(mi.convert(1.0, ft), 5280.0)
        self.assertAlmostEqual(yd.convert(1.0, inch), 36.0)

    def test_dimension_mismatch_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            m.convert(1.0, s)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)
        self.assertIn("cannot convert", str(ctx.exception))

    def test_non_finite_rejected(self):
        with self.assertRaises(NovaError):
            m.convert(float("nan"), km)

    def test_overflow_conversion_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            km.convert(1e308, cm)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)


class QuantityTests(unittest.TestCase):
    def test_add_same_dimension_different_units(self):
        total = Quantity(1.0, m) + Quantity(2.0, cm)
        self.assertAlmostEqual(total.value, 1.02)
        self.assertEqual(total.unit, m)

    def test_subtract_same_dimension(self):
        diff = Quantity(5.0, m) - Quantity(30.0, cm)
        self.assertAlmostEqual(diff.value, 4.7)
        self.assertEqual(diff.unit, m)

    def test_add_dimension_mismatch_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Quantity(1.0, m) + Quantity(1.0, s)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertIn("dimension mismatch", str(ctx.exception))

    def test_multiply_and_divide_dimensions(self):
        distance = Quantity(10.0, m)
        time = Quantity(2.0, s)
        speed = distance / time
        self.assertAlmostEqual(speed.value, 5.0)
        self.assertEqual(speed.dimension, Dimension({"length": 1, "time": -1}))
        area = distance * Quantity(3.0, m)
        self.assertEqual(area.dimension, Dimension({"length": 2}))
        self.assertAlmostEqual(area.value, 30.0)

    def test_scalar_multiplication_and_division(self):
        q = Quantity(2.0, m) * 3
        self.assertAlmostEqual(q.value, 6.0)
        q2 = 0.5 * Quantity(2.0, m)
        self.assertAlmostEqual(q2.value, 1.0)
        q3 = Quantity(2.0, m) / 4
        self.assertAlmostEqual(q3.value, 0.5)

    def test_division_by_zero_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Quantity(1.0, m) / 0
        self.assertEqual(ctx.exception.code, ErrorCode.DIVIDE_BY_ZERO)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)

    def test_to_conversion_preserves_dimension(self):
        q = Quantity(1500.0, m).to(km)
        self.assertAlmostEqual(q.value, 1.5)
        self.assertEqual(q.unit, km)


class MeasurementTests(unittest.TestCase):
    def test_add_uncertainty_propagation(self):
        a = Measurement(10.0, 0.1, m)
        b = Measurement(5.0, 0.2, m)
        c = a + b
        self.assertAlmostEqual(c.value, 15.0)
        self.assertAlmostEqual(c.uncertainty, (0.1 ** 2 + 0.2 ** 2) ** 0.5)
        self.assertEqual(c.unit, m)

    def test_sub_uncertainty_propagation(self):
        a = Measurement(10.0, 0.1, m)
        b = Measurement(5.0, 0.2, m)
        c = a - b
        self.assertAlmostEqual(c.value, 5.0)
        self.assertAlmostEqual(c.uncertainty, (0.1 ** 2 + 0.2 ** 2) ** 0.5)

    def test_add_dimension_mismatch_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Measurement(1.0, 0.1, m) + Measurement(1.0, 0.1, s)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)

    def test_mul_uncertainty_propagation_with_nominals(self):
        # (2.0 +/- 0.1) m * (3.0 +/- 0.2) m = 6.0 m^2
        # sigma = sqrt((3*0.1)^2 + (2*0.2)^2) = sqrt(0.09 + 0.16) = 0.5
        a = Measurement(2.0, 0.1, m)
        b = Measurement(3.0, 0.2, m)
        c = a * b
        self.assertAlmostEqual(c.value, 6.0)
        self.assertAlmostEqual(c.uncertainty, 0.5)
        self.assertEqual(c.dimension, Dimension({"length": 2}))

    def test_div_uncertainty_propagation_with_nominals(self):
        # (10.0 +/- 0.5) m / (2.0 +/- 0.1) s = 5.0 m/s
        # sigma = sqrt((0.5/2)^2 + (10*0.1/4)^2) = sqrt(0.0625 + 0.0625) = sqrt(0.125)
        a = Measurement(10.0, 0.5, m)
        b = Measurement(2.0, 0.1, s)
        c = a / b
        self.assertAlmostEqual(c.value, 5.0)
        self.assertAlmostEqual(c.uncertainty, (0.0625 + 0.0625) ** 0.5)
        self.assertEqual(c.dimension, Dimension({"length": 1, "time": -1}))

    def test_scalar_mul_div_uncertainty(self):
        a = Measurement(2.0, 0.1, m)
        b = a * 3
        self.assertAlmostEqual(b.value, 6.0)
        self.assertAlmostEqual(b.uncertainty, 0.3)
        c = a / 2
        self.assertAlmostEqual(c.value, 1.0)
        self.assertAlmostEqual(c.uncertainty, 0.05)

    def test_division_by_zero_measurement_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Measurement(1.0, 0.1, m) / Measurement(0.0, 0.0, s)
        self.assertEqual(ctx.exception.code, ErrorCode.DIVIDE_BY_ZERO)

    def test_overflow_propagation_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Measurement(1.0, 1e308, m) / Measurement(1e-308, 0.0, m)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)

    def test_conversion_scales_value_and_uncertainty(self):
        a = Measurement(1.0, 0.01, m).to(cm)
        self.assertAlmostEqual(a.value, 100.0)
        self.assertAlmostEqual(a.uncertainty, 1.0)
        self.assertEqual(a.unit, cm)

    def test_negative_uncertainty_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            Measurement(1.0, -0.1, m)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_relative_uncertainty(self):
        a = Measurement(10.0, 0.5, m)
        self.assertAlmostEqual(a.relative_uncertainty, 0.05)

    def test_alias_uncertainty_is_measurement(self):
        self.assertIs(Uncertainty, Measurement)

    def test_uncertainty_conversion_preserves_relative_precision(self):
        a = Measurement(1.0, 0.01, m).to(cm)
        self.assertAlmostEqual(a.value, 100.0)
        self.assertAlmostEqual(a.uncertainty, 1.0)
        self.assertEqual(a.unit, cm)
        # Relative uncertainty should be preserved: 0.01/1.0 = 0.01 = 1.0/100.0
        self.assertAlmostEqual(a.relative_uncertainty, 0.01)


class EvaluateLibraryTests(unittest.TestCase):
    def test_unit_add_and_sub(self):
        r = evaluate("core.unit.add", [Quantity(1.0, m), Quantity(50.0, cm)], "t")
        self.assertIsInstance(r, Quantity)
        self.assertAlmostEqual(r.value, 1.5)
        r2 = evaluate("core.unit.sub.checked", [Quantity(2.0, m), Quantity(50.0, cm)], "t")
        self.assertAlmostEqual(r2.value, 1.5)

    def test_unit_mul_div(self):
        r = evaluate("core.unit.mul", [Quantity(2.0, m), Quantity(3.0, m)], "t")
        self.assertAlmostEqual(r.value, 6.0)
        self.assertEqual(r.dimension, Dimension({"length": 2}))
        r2 = evaluate("core.unit.div.checked", [Quantity(10.0, m), Quantity(2.0, s)], "t")
        self.assertAlmostEqual(r2.value, 5.0)
        self.assertEqual(r2.dimension, Dimension({"length": 1, "time": -1}))

    def test_uncertainty_ops(self):
        a = Measurement(2.0, 0.1, m)
        b = Measurement(3.0, 0.2, m)
        add = evaluate("core.uncertainty.add", [a, b], "t")
        self.assertAlmostEqual(add.value, 5.0)
        self.assertAlmostEqual(add.uncertainty, (0.1 ** 2 + 0.2 ** 2) ** 0.5)
        mul = evaluate("core.uncertainty.mul", [a, b], "t")
        self.assertAlmostEqual(mul.value, 6.0)
        self.assertAlmostEqual(mul.uncertainty, 0.5)

    def test_dimension_mismatch_fails_closed(self):
        with self.assertRaises(NovaError) as ctx:
            evaluate("core.unit.add", [Quantity(1.0, m), Quantity(1.0, s)], "t")
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)

    def test_unknown_or_bad_args_fail_closed(self):
        with self.assertRaises(NovaError) as ctx:
            evaluate("core.unit.nope", [Quantity(1.0, m), Quantity(1.0, m)], "t")
        self.assertEqual(ctx.exception.code, ErrorCode.UNSUPPORTED_OPERATION)
        with self.assertRaises(NovaError):
            evaluate("core.unit.add", [1, 2], "t")
        with self.assertRaises(NovaError):
            evaluate("core.uncertainty.add", [1, 2], "t")

    def test_op_tables_shape(self):
        self.assertIn("core.unit.add", UNIT_OPS)
        self.assertIn("core.uncertainty.div", UNC_OPS)
        self.assertEqual(len(UNIT_OPS["core.unit.add.checked"]), 3)


class CoreIsolationTests(unittest.TestCase):
    def test_units_not_registered_in_core_ops(self):
        # Library layer must not silently become Core dispatchable operations.
        from nova import core

        self.assertNotIn("core.unit.add", core.OPS)
        self.assertNotIn("core.uncertainty.add", core.OPS)


if __name__ == "__main__":
    unittest.main()
