import unittest

from nova.core import NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text
from nova.wasm import execute_module_wasm, WasmUnsupported, node_path

from test_browser_verifier import NODE, run_js


SOURCE = """module lazy_region
graph positive {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph dangerous {
  input x: i64
  zero: i64 = const 0
  value: i64 = core.i64.div.checked(left: x, right: zero)
  out value = value
}
graph negative {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.sub.checked(left: x, right: one)
  out value = value
}
graph main {
  input condition: bool
  input x: i64
  answer: i64 = core.region.if(condition: condition, x: x, @then: positive, @else: negative)
  out answer = answer
}
"""

DANGEROUS_SOURCE = """module lazy_region_error
graph positive {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph dangerous {
  input x: i64
  zero: i64 = const 0
  value: i64 = core.i64.div.checked(left: x, right: zero)
  out value = value
}
graph main {
  input condition: bool
  input x: i64
  answer: i64 = core.region.if(condition: condition, x: x, @then: positive, @else: dangerous)
  out answer = answer
}
"""


class ConditionalRegionTests(unittest.TestCase):
    def test_only_selected_region_executes_on_both_python_executors(self):
        module = parse_text(DANGEROUS_SOURCE)
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, {"condition": True, "x": 40}), {"answer": 41})
            with self.assertRaisesRegex(NovaError, "division by zero"):
                execute(module, "main", {}, {"condition": False, "x": 40})

    def test_text_parser_extracts_region_attributes(self):
        module = parse_text(SOURCE)
        conditional = next(n for n in module["graphs"][-1]["nodes"] if n["op"] == "core.region.if")
        self.assertEqual(conditional["attributes"], {"then": "positive", "else": "negative"})
        self.assertEqual(set(conditional["inputs"]), {"condition", "x"})

    def test_browser_receipt_reproduces_selected_region_only(self):
        module = parse_text(DANGEROUS_SOURCE)
        receipt = make_receipt(module, "main", {"condition": True, "x": 40})
        self.assertEqual(receipt["result"], {"answer": 41})
        self.assertEqual(verify_receipt(receipt), [])
        if NODE:
            self.assertEqual(run_js({"lazy": receipt}), {"lazy": "verified"})

    def test_both_regions_are_statically_validated_even_when_unselected(self):
        module = parse_text(DANGEROUS_SOURCE)
        dangerous = next(g for g in module["graphs"] if g["name"] == "dangerous")
        operation = next(n for n in dangerous["nodes"] if n["op"] == "core.i64.div.checked")
        operation["inputs"]["right"] = "missing.value"
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "missing producer node"):
                execute(module, "main", {}, {"condition": True, "x": 40})

    def test_branch_result_signature_must_match(self):
        module = parse_text(SOURCE)
        negative = next(g for g in module["graphs"] if g["name"] == "negative")
        negative["nodes"][1]["outputs"]["value"] = "f64"
        negative["nodes"][1]["attributes"]["value"] = 1.0
        negative["nodes"][2]["outputs"]["value"] = "f64"
        negative["nodes"][2]["inputs"] = {
            "left": "x.value", "right": "one.value"
        }
        with self.assertRaises(NovaError):
            execute_module(module, "main", {}, {"condition": True, "x": 40})

    @unittest.skipUnless(node_path(), "node is not installed")
    def test_wasm_reports_conditional_region_as_unsupported(self):
        module = parse_text(SOURCE)
        with self.assertRaises(WasmUnsupported):
            execute_module_wasm(module, "main", {}, {"condition": True, "x": 40})


if __name__ == "__main__":
    unittest.main()
