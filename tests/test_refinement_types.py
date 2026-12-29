import unittest

from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.refinement import (
    RefinementRegistry,
    RefinementType,
    check_value,
    try_construct,
)


class RefinementTypeTests(unittest.TestCase):
    def setUp(self):
        self.month = RefinementType("Month", "i32", 1, 12)

    def test_interval_edges_are_inclusive(self):
        self.assertEqual(check_value(self.month, 1).value, 1)
        self.assertEqual(check_value(self.month, 12).value, 12)

    def test_out_of_range_is_typed_and_carries_structured_context(self):
        for value in (0, 13, True, 1.0, "6", -(2**40)):
            with self.subTest(value=value):
                with self.assertRaises(NovaError) as caught:
                    check_value(self.month, value, where="input month")
                self.assertEqual(caught.exception.code, ErrorCode.INVALID_INPUT)
                self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)
                self.assertEqual(caught.exception.payload, {
                    "where": "input month", "type": "Month", "base_type": "i32",
                    "minimum": 1, "maximum": 12,
                })

    def test_checked_constructor_returns_result_instead_of_raising_for_bad_value(self):
        good = try_construct(self.month, 7)
        self.assertTrue(good.ok)
        self.assertEqual(good.unwrap().value, 7)

        bad = try_construct(self.month, 0)
        self.assertFalse(bad.ok)
        self.assertIsNone(bad.value)
        self.assertEqual(bad.error.code, ErrorCode.INVALID_INPUT)

    def test_registry_is_deterministic_and_rejects_duplicate_names(self):
        registry = RefinementRegistry([
            RefinementType("Month", "i32", 1, 12),
            RefinementType("Percent", "u64", 0, 100),
        ])
        self.assertEqual(registry.names(), ("Month", "Percent"))
        self.assertTrue(registry.construct("Percent", 100).ok)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            registry.register(self.month)

    def test_invalid_host_value_is_not_repr_evaluated(self):
        class HostValue:
            def __repr__(self):
                raise AssertionError("host repr must not run during validation")

        with self.assertRaises(NovaError) as caught:
            check_value(self.month, HostValue())
        self.assertIn("HostValue", str(caught.exception))
        self.assertEqual(caught.exception.code, ErrorCode.INVALID_INPUT)

    def test_unsafe_or_unbounded_predicate_shapes_are_not_accepted(self):
        for args in (
            ("bad-name", "i32", 1, 12),
            ("Month", "f64", 1, 12),
            ("Month", "i32", True, 12),
            ("Month", "i32", 12, 1),
            ("Month", "u64", -1, 12),
            ("Month", "i32", -(2**40), 12),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                RefinementType(*args)


if __name__ == "__main__":
    unittest.main()
