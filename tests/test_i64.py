import unittest

from nova.core import NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

from test_browser_verifier import NODE, run_js

TEMPLATE = """module t
graph main {{
  input a: i64
  input b: i64
  r: i64 = core.i64.{op}.checked(left: a, right: b)
  out r = r
}}
"""
MAX, MIN = 2**63 - 1, -(2**63)


def both(src, inputs):
    module = parse_text(src)
    return (execute_module(module, None, {}, inputs), execute_module_compiled(module, None, {}, inputs))


class I64Tests(unittest.TestCase):
    def test_checked_boundaries(self):
        for op, a, b, ok in (("add", MAX, 1, False), ("add", MAX - 1, 1, True), ("sub", MIN, 1, False),
                             ("mul", 2**32, 2**31, False), ("mul", 2**32, 2**30, True),
                             ("div", MIN, -1, False), ("div", 7, 0, False), ("rem", 7, 0, False)):
            src = TEMPLATE.format(op=op)
            if ok:
                x, y = both(src, {"a": a, "b": b})
                self.assertEqual(x, y)
            else:
                for run in (execute_module, execute_module_compiled):
                    with self.assertRaises(NovaError, msg=(op, a, b)):
                        run(parse_text(src), None, {}, {"a": a, "b": b})

    def test_division_truncates_toward_zero(self):
        self.assertEqual(both(TEMPLATE.format(op="div"), {"a": -7, "b": 2})[0], {"r": -3})
        self.assertEqual(both(TEMPLATE.format(op="rem"), {"a": -7, "b": 2})[0], {"r": -1})

    def test_inputs_are_range_checked(self):
        with self.assertRaises(NovaError):
            execute_module(parse_text(TEMPLATE.format(op="add")), None, {}, {"a": 2**63, "b": 0})
        with self.assertRaises(NovaError):
            execute_module(parse_text(TEMPLATE.format(op="add")), None, {}, {"a": True, "b": 0})

    def test_no_implicit_mixing_with_i32(self):
        src = "module t\ngraph main {\n input a: i32\n input b: i64\n r: i64 = core.i64.add.checked(left: a, right: b)\n out r = r\n}\n"
        with self.assertRaises(NovaError):
            execute_module(parse_text(src), None, {}, {"a": 1, "b": 2})

    def test_receipt_roundtrip_and_browser_verifies(self):
        r = make_receipt(parse_text(TEMPLATE.format(op="mul")), inputs={"a": 2**40, "b": 2**20})
        self.assertEqual(r["result"], {"r": 2**60})
        self.assertEqual(verify_receipt(r), [])
        if NODE:
            self.assertEqual(run_js({"big": r}), {"big": "verified"})
            small = make_receipt(parse_text(TEMPLATE.format(op="add")), inputs={"a": 1, "b": 2})
            self.assertEqual(run_js({"small": small}), {"small": "verified"})


if __name__ == "__main__":
    unittest.main()


class I64ComparisonAndCastTests(unittest.TestCase):
    def test_all_comparisons_at_equal_and_extreme_values(self):
        operations = {
            "eq": lambda a, b: a == b,
            "ne": lambda a, b: a != b,
            "lt": lambda a, b: a < b,
            "le": lambda a, b: a <= b,
            "gt": lambda a, b: a > b,
            "ge": lambda a, b: a >= b,
        }
        pairs = ((MIN, MIN), (MIN, MAX), (MAX, MIN), (-1, 0), (0, 0))
        for op, expected_fn in operations.items():
            src = (f"module t\ngraph main {{\n input a: i64\n input b: i64\n"
                   f" r: bool = core.i64.{op}(left: a, right: b)\n out r = r\n}}\n")
            for a, b in pairs:
                with self.subTest(op=op, a=a, b=b):
                    expected = {"r": expected_fn(a, b)}
                    self.assertEqual(both(src, {"a": a, "b": b}), (expected, expected))

    def test_i32_to_i64_widening_is_exact_at_boundaries(self):
        src = ("module t\ngraph main {\n input value: i32\n"
               " widened: i64 = core.i32.to_i64(value: value)\n out result = widened\n}\n")
        for value in (-(2**31), -1, 0, 1, 2**31 - 1):
            with self.subTest(value=value):
                expected = {"result": value}
                self.assertEqual(both(src, {"value": value}), (expected, expected))

    def test_i64_to_i32_checked_narrowing_accepts_edges_and_rejects_outside(self):
        src = ("module t\ngraph main {\n input value: i64\n"
               " narrowed: i32 = core.i64.to_i32.checked(value: value)\n out result = narrowed\n}\n")
        for value in (-(2**31), 0, 2**31 - 1):
            with self.subTest(value=value):
                expected = {"result": value}
                self.assertEqual(both(src, {"value": value}), (expected, expected))
        for value in (-(2**31) - 1, 2**31):
            with self.subTest(value=value):
                module = parse_text(src)
                for executor in (execute_module, execute_module_compiled):
                    with self.assertRaisesRegex(NovaError, "does not fit in i32"):
                        executor(module, None, {}, {"value": value})
