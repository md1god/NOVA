import unittest
from pathlib import Path

from nova.core import Budget, NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import digest, make_receipt, verify_receipt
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
    def test_checked_in_example_parses_and_runs_on_both_python_executors(self):
        source = Path(__file__).resolve().parents[1] / "examples" / "conditional_region.nova"
        module = parse_text(source.read_text(encoding="utf-8"))
        for given, expected in (
            ({"is_positive": True, "amount": 41}, {"result": 42}),
            ({"is_positive": False, "amount": 41}, {"result": 40}),
        ):
            self.assertEqual(execute_module(module, "main", {}, given), expected)
            self.assertEqual(execute_module_compiled(module, "main", {}, given), expected)

    def test_only_selected_region_executes_on_both_python_executors(self):
        module = parse_text(DANGEROUS_SOURCE)
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, {"condition": True, "x": 40}), {"answer": 41})
            with self.assertRaisesRegex(NovaError, "division by zero"):
                execute(module, "main", {}, {"condition": False, "x": 40})

    def test_interpreter_budget_accounts_only_selected_region_peak(self):
        module = parse_text(DANGEROUS_SOURCE)
        with self.assertRaisesRegex(NovaError, "step budget"):
            execute_module(module, "main", {}, {"condition": True, "x": 40}, budget=Budget(max_steps=5))
        self.assertEqual(
            execute_module(module, "main", {}, {"condition": True, "x": 40}, budget=Budget(max_steps=6)),
            {"answer": 41},
        )
        with self.assertRaisesRegex(NovaError, "memory budget"):
            execute_module(module, "main", {}, {"condition": True, "x": 40}, budget=Budget(max_cells=4))
        self.assertEqual(
            execute_module(module, "main", {}, {"condition": True, "x": 40}, budget=Budget(max_cells=5)),
            {"answer": 41},
        )

    def test_both_valid_branch_choices_match_across_python_executors(self):
        module = parse_text(SOURCE)
        cases = [
            ({"condition": True, "x": 40}, {"answer": 41}),
            ({"condition": False, "x": 40}, {"answer": 39}),
        ]
        for given, expected in cases:
            self.assertEqual(execute_module(module, "main", {}, given), expected)
            self.assertEqual(execute_module_compiled(module, "main", {}, given), expected)

    def test_both_valid_branch_receipts_reproduce_in_browser(self):
        if not NODE:
            self.skipTest("node is not installed")
        module = parse_text(SOURCE)
        then_receipt = make_receipt(module, "main", {"condition": True, "x": 40})
        else_receipt = make_receipt(module, "main", {"condition": False, "x": 40})
        self.assertEqual(then_receipt["result"], {"answer": 41})
        self.assertEqual(else_receipt["result"], {"answer": 39})
        self.assertEqual(run_js({"then": then_receipt, "else": else_receipt}),
                         {"then": "verified", "else": "verified"})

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
        module["graphs"].append({
            "name": "float_region",
            "nodes": [
                {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                 "outputs": {"value": "i64"}, "attributes": {}},
                {"id": "value", "op": "core.const", "version": 1, "inputs": {},
                 "outputs": {"value": "f64"}, "attributes": {"value": 1.0}},
            ],
            "outputs": {"value": "value.value"},
        })
        main = next(g for g in module["graphs"] if g["name"] == "main")
        conditional = next(n for n in main["nodes"] if n["op"] == "core.region.if")
        conditional["attributes"]["else"] = "float_region"
        with self.assertRaisesRegex(NovaError, "same type|incorrect output type"):
            execute_module(module, "main", {}, {"condition": True, "x": 40})

    def test_browser_rejects_malformed_unselected_region(self):
        if not NODE:
            self.skipTest("node is not installed")
        module = parse_text(DANGEROUS_SOURCE)
        receipt = make_receipt(module, "main", {"condition": True, "x": 40})
        dangerous = next(g for g in receipt["module"]["graphs"] if g["name"] == "dangerous")
        operation = next(n for n in dangerous["nodes"] if n["op"] == "core.i64.div.checked")
        operation["inputs"]["right"] = "absent.value"
        receipt["digests"]["module"] = digest(receipt["module"])
        self.assertEqual(run_js({"malformed": receipt}), {"malformed": "failed"})

    @unittest.skipUnless(node_path(), "node is not installed")
    def test_wasm_reports_conditional_region_as_unsupported(self):
        module = parse_text(SOURCE)
        with self.assertRaises(WasmUnsupported):
            execute_module_wasm(module, "main", {}, {"condition": True, "x": 40})


if __name__ == "__main__":
    unittest.main()
