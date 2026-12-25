import unittest

from nova.core import NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

from test_browser_verifier import NODE, run_js

TEMPLATE = """module t
graph main {{
  input a: u64
  input b: u64
  r: u64 = core.u64.{op}.checked(left: a, right: b)
  out r = r
}}
"""
MAX, MIN = 2**64 - 1, 0


def both(src, inputs):
    module = parse_text(src)
    return (execute_module(module, None, {}, inputs), execute_module_compiled(module, None, {}, inputs))


class U64Tests(unittest.TestCase):
    def test_checked_boundaries(self):
        for op, a, b, ok in (("add", MAX, 1, False), ("add", MAX - 1, 1, True), ("sub", MIN, 1, False),
                             ("mul", 2**33, 2**32, False), ("mul", 2**32, 2**31, True),
                             ("div", 7, 0, False), ("rem", 7, 0, False)):
            src = TEMPLATE.format(op=op)
            if ok:
                x, y = both(src, {"a": a, "b": b})
                self.assertEqual(x, y)
            else:
                for run in (execute_module, execute_module_compiled):
                    with self.assertRaises(NovaError, msg=(op, a, b)):
                        run(parse_text(src), None, {}, {"a": a, "b": b})

    def test_division_truncates_toward_zero(self):
        self.assertEqual(both(TEMPLATE.format(op="div"), {"a": 7, "b": 2})[0], {"r": 3})
        self.assertEqual(both(TEMPLATE.format(op="rem"), {"a": 7, "b": 2})[0], {"r": 1})

    def test_inputs_are_range_checked(self):
        with self.assertRaises(NovaError):
            execute_module(parse_text(TEMPLATE.format(op="add")), None, {}, {"a": 2**64, "b": 0})
        with self.assertRaises(NovaError):
            execute_module(parse_text(TEMPLATE.format(op="add")), None, {}, {"a": -1, "b": 0})
        with self.assertRaises(NovaError):
            execute_module(parse_text(TEMPLATE.format(op="add")), None, {}, {"a": True, "b": 0})

    def test_no_implicit_mixing_with_i64(self):
        src = "module t\ngraph main {\n input a: i64\n input b: u64\n r: u64 = core.u64.add.checked(left: a, right: b)\n out r = r\n}\n"
        with self.assertRaises(NovaError):
            execute_module(parse_text(src), None, {}, {"a": 1, "b": 2})

    def test_i64_u64_casts(self):
        to_u = "module t\ngraph main {\n input x: i64\n r: u64 = core.i64.to_u64.checked(value: x)\n out r = r\n}\n"
        to_i = "module t\ngraph main {\n input x: u64\n r: i64 = core.u64.to_i64.checked(value: x)\n out r = r\n}\n"
        self.assertEqual(both(to_u, {"x": 0})[0], {"r": 0})
        self.assertEqual(both(to_u, {"x": 2**63 - 1})[0], {"r": 2**63 - 1})
        self.assertEqual(both(to_i, {"x": 2**63 - 1})[0], {"r": 2**63 - 1})
        self.assertEqual(both(to_i, {"x": 0})[0], {"r": 0})
        for run in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(parse_text(to_u), None, {}, {"x": -1})
            with self.assertRaises(NovaError):
                run(parse_text(to_i), None, {}, {"x": 2**63})

    def test_receipt_roundtrip_and_browser_verifies(self):
        r = make_receipt(parse_text(TEMPLATE.format(op="mul")), inputs={"a": 2**32, "b": 2**20})
        self.assertEqual(r["result"], {"r": 2**52})
        self.assertEqual(verify_receipt(r), [])
        if NODE:
            self.assertEqual(run_js({"big": r}), {"big": "verified"})



    def test_u64_error_codes_and_categories(self):
        """Verify that NovaError raises from u64 operations carry correct code/category."""
        from nova.errors import ErrorCode, ErrorCategory
        import inspect
        from nova.uint64 import evaluate

        # Test 1: value does not fit in u64 -> OVERFLOW, EXECUTION
        try:
            evaluate("core.i64.to_u64.checked", [2**64], "where")
        except NovaError as err:
            self.assertEqual(err.code, ErrorCode.OVERFLOW)
            self.assertEqual(err.category, ErrorCategory.EXECUTION)
        else:
            self.fail("Expected NovaError for u64 overflow")

        # Test 2: value does not fit in i64 -> OVERFLOW, EXECUTION
        try:
            evaluate("core.u64.to_i64.checked", [2**63], "where")
        except NovaError as err:
            self.assertEqual(err.code, ErrorCode.OVERFLOW)
            self.assertEqual(err.category, ErrorCategory.EXECUTION)
        else:
            self.fail("Expected NovaError for i64 overflow")

        # Test 3: division by zero -> DIVIDE_BY_ZERO, EXECUTION
        try:
            evaluate("core.u64.div", [7, 0], "where")
        except NovaError as err:
            self.assertEqual(err.code, ErrorCode.DIVIDE_BY_ZERO)
            self.assertEqual(err.category, ErrorCategory.EXECUTION)
        else:
            self.fail("Expected NovaError for division by zero")

        # Test 4: checked arithmetic overflow -> OVERFLOW, EXECUTION
        try:
            evaluate("core.u64.add", [2**64 - 1, 2], "where")
        except NovaError as err:
            self.assertEqual(err.code, ErrorCode.OVERFLOW)
            self.assertEqual(err.category, ErrorCategory.EXECUTION)
        else:
            self.fail("Expected NovaError for arithmetic overflow")

if __name__ == "__main__":
    unittest.main()
