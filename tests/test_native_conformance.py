"""Differential conformance tests for the restricted native C11 executor."""
from pathlib import Path
import unittest

from nova import conformance, native


ROOT = Path(__file__).resolve().parents[1]
CASE_ROOT = ROOT / "conformance"


@unittest.skipUnless(native.compiler_path() is not None, "host C compiler is required")
class NativeConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {
            (case.kind, case.name): case
            for case in conformance.load_cases(CASE_ROOT)
        }

    def run_named_case(self, kind: str, name: str) -> None:
        key = (kind, name)
        self.assertIn(key, self.cases, f"missing conformance fixture {kind}/{name}")
        conformance.run_case(self.cases[key], native.execute_module_native)

    def test_supported_scalar_valid_fixtures_match_reference_results(self):
        for name in (
            "arith-add-sub-mul",
            "bool-truth-tables",
            "contracts-hold",
            "div-rem-truncate-toward-zero",
            "empty-graph-no-outputs",
            "input-add",
            "input-bool-select",
            "multiple-graphs-select-second",
            "wrapping-boundaries",
            "wrapping-with-inputs",
        ):
            with self.subTest(fixture=name):
                self.run_named_case("valid", name)

    def test_checked_runtime_errors_remain_errors_not_unsupported_skips(self):
        for name in (
            "contract-postcondition-fails",
            "contract-precondition-fails",
            "div-by-zero",
            "div-int-min-by-minus-one",
            "overflow-add",
            "overflow-mul",
            "overflow-sub",
        ):
            with self.subTest(fixture=name):
                self.run_named_case("invalid", name)

    def test_unsupported_types_are_reported_as_skipped_not_passed(self):
        case = self.cases[("valid", "f64-arith-and-compare")]
        with self.assertRaises(conformance.Skipped):
            conformance.run_case(case, native.execute_module_native)
        self.assertTrue(native.NativeUnsupported.unsupported_by_backend)


if __name__ == "__main__":
    unittest.main()
