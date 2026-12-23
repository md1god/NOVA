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

    def test_receipt_roundtrip_and_browser_is_unsupported(self):
        r = make_receipt(parse_text(TEMPLATE.format(op="mul")), inputs={"a": 2**40, "b": 2**20})
        self.assertEqual(r["result"], {"r": 2**60})
        self.assertEqual(verify_receipt(r), [])
        if NODE:
            self.assertEqual(run_js({"big": r}), {"big": "unsupported"})
            small = make_receipt(parse_text(TEMPLATE.format(op="add")), inputs={"a": 1, "b": 2})
            self.assertEqual(run_js({"small": small}), {"small": "unsupported"})


if __name__ == "__main__":
    unittest.main()
