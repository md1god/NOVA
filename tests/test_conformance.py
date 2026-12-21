import unittest
from pathlib import Path

from nova.conformance import load_cases, run_case

ROOT = Path(__file__).resolve().parent.parent / "conformance"
CASES = load_cases(ROOT)


class ConformanceSuite(unittest.TestCase):
    def test_suite_is_not_empty_and_covers_both_kinds(self):
        kinds = {case.kind for case in CASES}
        self.assertEqual(kinds, {"valid", "invalid"})
        self.assertGreaterEqual(len(CASES), 40)

    def test_runner_detects_nonconformance(self):
        from nova.conformance import Case
        from nova.core import execute_module

        good = next(c for c in CASES if c.name == "arith-add-sub-mul")
        run_case(good)
        wrong = Case(good.name, "valid", good.path, {"result": {"product": 0}})
        with self.assertRaises(AssertionError):
            run_case(wrong)
        # A backend that never rejects anything fails the invalid cases.
        lenient = lambda module, graph, caps, inputs=None: {}
        bad = next(c for c in CASES if c.name == "dependency-cycle")
        with self.assertRaises(AssertionError):
            run_case(bad, lenient)
        run_case(bad, execute_module)


def _make(case):
    def test(self):
        run_case(case)
    return test


for _case in CASES:
    setattr(ConformanceSuite, "test_" + _case.kind + "_" + _case.name.replace("-", "_"), _make(_case))


if __name__ == "__main__":
    unittest.main()
