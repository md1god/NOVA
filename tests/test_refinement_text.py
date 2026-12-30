"""Refined integer types in NOVA Text lower to ordinary run-time contracts."""
import unittest

from nova.core import execute_module
from nova.errors import NovaError
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text
from test_conformance_agreement import NODE, run_js

QUARTER = """module m
type Month = i32 between 1 and 12
graph main {
 input m: Month
 two: i32 = const 2
 three: i32 = const 3
 sum: i32 = core.i32.add.checked(left: m, right: two)
 q: i32 = core.i32.div.checked(left: sum, right: three)
 out q = q
}
"""


class RefinedTypes(unittest.TestCase):
    def test_values_in_range_run_on_both_executors(self):
        module = parse_text(QUARTER)
        for month, quarter in ((1, 1), (4, 2), (12, 4)):
            for run in (execute_module, execute_module_compiled):
                self.assertEqual(run(module, "main", {}, {"m": month}), {"q": quarter})

    def test_input_outside_the_range_stops_the_run(self):
        module = parse_text(QUARTER)
        for bad in (0, 13, -1):
            for run in (execute_module, execute_module_compiled):
                with self.assertRaisesRegex(NovaError, "precondition failed"):
                    run(module, "main", {}, {"m": bad})

    def test_constant_outside_the_range_is_rejected_before_running(self):
        with self.assertRaisesRegex(NovaError, "outside refinement Month"):
            parse_text("module m\ntype Month = i32 between 1 and 12\ngraph g {\n x: Month = const 13\n out r = x\n}\n")

    def test_computed_result_is_checked(self):
        module = parse_text("module m\ntype Small = i64 between 0 and 10\ngraph g {\n input a: i64\n"
                            " b: Small = core.i64.add.checked(left: a, right: a)\n out r = b\n}\n")
        self.assertEqual(execute_module(module, inputs={"a": 5}), {"r": 10})
        with self.assertRaisesRegex(NovaError, "precondition failed"):
            execute_module(module, inputs={"a": 6})

    def test_bad_declarations_are_rejected(self):
        for line in ("type month = i32 between 1 and 2", "type M = i32 between 3 and 2",
                     "type M = f64 between 1 and 2", "type M = i32 between 0 and 9999999999"):
            with self.subTest(line=line), self.assertRaises(NovaError):
                parse_text("module m\n" + line + "\ngraph g {\n a: i32 = const 1\n out r = a\n}\n")

    def test_receipt_replays_in_python_and_browser(self):
        receipt = make_receipt(parse_text(QUARTER), "main", {"m": 7})
        self.assertEqual(verify_receipt(receipt), [])
        if NODE:
            self.assertEqual(run_js({"r": receipt})["r"]["status"], "verified")
            forged = dict(receipt, inputs={"m": 13})
            self.assertNotEqual(run_js({"r": forged})["r"]["status"], "verified")


if __name__ == "__main__":
    unittest.main()
