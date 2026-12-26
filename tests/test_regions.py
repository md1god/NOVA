import unittest
from pathlib import Path

from nova.core import Budget, Limits, NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import digest, make_receipt, verify_receipt
from nova.text import parse_text
from nova.wasm import execute_module_wasm, node_path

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


NESTED_SOURCE = """module nested_lazy_region
graph add_two {
  input x: i64
  two: i64 = const 2
  value: i64 = core.i64.add.checked(left: x, right: two)
  out value = value
}
graph add_one {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph sub_one {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.sub.checked(left: x, right: one)
  out value = value
}
graph sub_two {
  input x: i64
  two: i64 = const 2
  value: i64 = core.i64.sub.checked(left: x, right: two)
  out value = value
}
graph dangerous {
  input x: i64
  zero: i64 = const 0
  value: i64 = core.i64.div.checked(left: x, right: zero)
  out value = value
}
graph nested_true {
  input inner: bool
  input x: i64
  value: i64 = core.region.if(condition: inner, x: x, @then: add_two, @else: add_one)
  out value = value
}
graph nested_false {
  input inner: bool
  input x: i64
  value: i64 = core.region.if(condition: inner, x: x, @then: sub_one, @else: sub_two)
  out value = value
}
graph main {
  input outer: bool
  input inner: bool
  input x: i64
  answer: i64 = core.region.if(condition: outer, inner: inner, x: x, @then: nested_true, @else: nested_false)
  out answer = answer
}
"""


def _nested_depth_module(region_count: int) -> dict:
    """Build a linear conditional-region chain; every nested region has one i64 input."""
    graphs = [{
        "name": "leaf",
        "nodes": [
            {"id": "x", "op": "core.input", "version": 1, "inputs": {},
             "outputs": {"value": "i64"}, "attributes": {}},
        ],
        "outputs": {"value": "x.value"},
    }]
    for index in reversed(range(region_count)):
        graphs.append({
            "name": f"region_{index}",
            "nodes": [
                {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                 "outputs": {"value": "i64"}, "attributes": {}},
                {"id": "choose", "op": "core.const", "version": 1, "inputs": {},
                 "outputs": {"value": "bool"}, "attributes": {"value": True}},
                {"id": "nested", "op": "core.region.if", "version": 1,
                 "inputs": {"condition": "choose.value", "x": "x.value"},
                 "outputs": {"value": "i64"},
                 "attributes": {"then": f"region_{index + 1}" if index + 1 < region_count else "leaf",
                                "else": "leaf"}},
            ],
            "outputs": {"value": "nested.value"},
        })
    graphs.append({
        "name": "main",
        "nodes": [
            {"id": "condition", "op": "core.input", "version": 1, "inputs": {},
             "outputs": {"value": "bool"}, "attributes": {}},
            {"id": "x", "op": "core.input", "version": 1, "inputs": {},
             "outputs": {"value": "i64"}, "attributes": {}},
            {"id": "nested", "op": "core.region.if", "version": 1,
             "inputs": {"condition": "condition.value", "x": "x.value"},
             "outputs": {"value": "i64"},
             "attributes": {"then": "region_0" if region_count else "leaf", "else": "leaf"}},
        ],
        "outputs": {"answer": "nested.value"},
    })
    return {"format": "nova.graph/0.1", "module": "nested-depth", "graphs": graphs}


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

    def test_nested_region_nodes_share_the_parent_step_and_work_budgets(self):
        module = _nested_depth_module(1)
        inputs = {"condition": True, "x": 7}
        with self.assertRaisesRegex(NovaError, "step budget"):
            execute_module(module, "main", {}, inputs, budget=Budget(max_steps=6))
        self.assertEqual(
            execute_module(module, "main", {}, inputs, budget=Budget(max_steps=7)),
            {"answer": 7},
        )
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, "main", {}, inputs, budget=Budget(max_work=6))
        self.assertEqual(
            execute_module(module, "main", {}, inputs, budget=Budget(max_work=7)),
            {"answer": 7},
        )

    def test_nested_regions_inside_loop_body_share_the_parent_budgets(self):
        module = parse_text("""module loop_region_budget
graph passthrough {
  input x: i32
  out value = x
}
graph body {
  input i: i32
  input limit: i32
  choose: bool = const true
  carried: i32 = core.region.if(condition: choose, x: i, @then: passthrough, @else: passthrough)
  one: i32 = const 1
  next: i32 = core.i32.add.checked(left: carried, right: one)
  more: bool = core.i32.lt(left: next, right: limit)
  out continue = more
  out next_i = next
}
graph main {
  input limit: i32
  zero: i32 = const 0
  result: i32 = core.loop.fold(i: zero, limit: limit, @body: body, @max_iters: 1, @result: i)
  out result = result
}
""")
        inputs = {"limit": 2}
        with self.assertRaisesRegex(NovaError, "step budget"):
            execute_module(module, "main", {}, inputs, budget=Budget(max_steps=18))
        self.assertEqual(
            execute_module(module, "main", {}, inputs, budget=Budget(max_steps=19)),
            {"result": 1},
        )
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, "main", {}, inputs, budget=Budget(max_work=18))
        self.assertEqual(
            execute_module(module, "main", {}, inputs, budget=Budget(max_work=19)),
            {"result": 1},
        )

    def test_region_work_limit_is_shared_across_loop_body_iterations(self):
        module = parse_text("""module loop_region_work
graph branch {
  input x: i32
  out value = x
}
graph body {
  input x: i32
  input i: i32
  input limit: i32
  choose: bool = const true
  carried: i32 = core.region.if(condition: choose, x: x, @then: branch, @else: branch)
  one: i32 = const 1
  next_i: i32 = core.i32.add.checked(left: i, right: one)
  more: bool = core.i32.lt(left: next_i, right: limit)
  out continue = more
  out next_i = next_i
  out next_x = carried
}
graph main {
  input limit: i32
  zero: i32 = const 0
  start: i32 = const 42
  result: i32 = core.loop.fold(x: start, i: zero, limit: limit, @body: body, @max_iters: 2, @result: x)
  out result = result
}
""")
        inputs = {"limit": 3}
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "conditional-region work"):
                execute(module, "main", {}, inputs, limits=Limits(max_region_work=2))
            self.assertEqual(
                execute(module, "main", {}, inputs, limits=Limits(max_region_work=3)),
                {"result": 42},
            )

    def test_shared_region_execution_has_cumulative_work_limit_on_both_python_backends(self):
        module = parse_text("""module repeated_regions
graph branch {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph main {
  input condition: bool
  input x: i64
  first: i64 = core.region.if(condition: condition, x: x, @then: branch, @else: branch)
  second: i64 = core.region.if(condition: condition, x: first, @then: branch, @else: branch)
  out result = second
}
""")
        inputs = {"condition": True, "x": 40}
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "conditional-region work"):
                execute(module, "main", {}, inputs, limits=Limits(max_region_work=5))
            self.assertEqual(
                execute(module, "main", {}, inputs, limits=Limits(max_region_work=6)),
                {"result": 42},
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

    def test_nested_conditional_example_runs_on_both_python_executors(self):
        source = Path(__file__).resolve().parents[1] / "examples" / "nested_conditional_region.nova"
        module = parse_text(source.read_text(encoding="utf-8"))
        cases = (
            ({"outer": True, "inner": True, "x": 40}, {"answer": 42}),
            ({"outer": True, "inner": False, "x": 40}, {"answer": 41}),
            ({"outer": False, "inner": True, "x": 40}, {"answer": 39}),
            ({"outer": False, "inner": False, "x": 40}, {"answer": 38}),
        )
        for given, expected in cases:
            self.assertEqual(execute_module(module, "main", {}, given), expected)
            self.assertEqual(execute_module_compiled(module, "main", {}, given), expected)

    def test_nested_conditional_regions_execute_on_both_python_executors(self):
        module = parse_text(NESTED_SOURCE)
        cases = (
            ({"outer": True, "inner": True, "x": 40}, {"answer": 42}),
            ({"outer": True, "inner": False, "x": 40}, {"answer": 41}),
            ({"outer": False, "inner": True, "x": 40}, {"answer": 39}),
            ({"outer": False, "inner": False, "x": 40}, {"answer": 38}),
        )
        for given, expected in cases:
            self.assertEqual(execute_module(module, "main", {}, given), expected)
            self.assertEqual(execute_module_compiled(module, "main", {}, given), expected)

    def test_nested_conditional_browser_receipt_reproduces(self):
        if not NODE:
            self.skipTest("node is not installed")
        module = parse_text(NESTED_SOURCE)
        receipts = {
            "outer_then_inner_then": make_receipt(module, "main", {"outer": True, "inner": True, "x": 40}),
            "outer_then_inner_else": make_receipt(module, "main", {"outer": True, "inner": False, "x": 40}),
            "outer_else_inner_then": make_receipt(module, "main", {"outer": False, "inner": True, "x": 40}),
            "outer_else_inner_else": make_receipt(module, "main", {"outer": False, "inner": False, "x": 40}),
        }
        self.assertEqual(
            {name: value["result"]["answer"] for name, value in receipts.items()},
            {"outer_then_inner_then": 42, "outer_then_inner_else": 41,
             "outer_else_inner_then": 39, "outer_else_inner_else": 38},
        )
        self.assertEqual(set(run_js(receipts).values()), {"verified"})

    def test_nested_conditional_remains_lazy(self):
        module = parse_text(NESTED_SOURCE)
        nested = next(g for g in module["graphs"] if g["name"] == "nested_true")
        operation = next(n for n in nested["nodes"] if n["op"] == "core.region.if")
        operation["attributes"]["else"] = "dangerous"
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, {"outer": True, "inner": True, "x": 40}),
                             {"answer": 42})
            with self.assertRaisesRegex(NovaError, "division by zero"):
                execute(module, "main", {}, {"outer": True, "inner": False, "x": 40})

    def test_recursive_conditional_region_references_are_rejected(self):
        module = _nested_depth_module(1)
        nested = next(g for g in module["graphs"] if g["name"] == "region_0")
        operation = next(n for n in nested["nodes"] if n["op"] == "core.region.if")
        operation["attributes"]["else"] = "region_0"
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "recursive conditional-region graph reference cycle"):
                execute(module, "main", {}, {"condition": True, "x": 7})

    def test_graph_size_limits_precede_region_reference_analysis(self):
        module = _nested_depth_module(1)
        region = next(g for g in module["graphs"] if g["name"] == "region_0")
        conditional = next(n for n in region["nodes"] if n["op"] == "core.region.if")
        conditional["attributes"]["else"] = "region_0"  # a valid-signature cycle
        with self.assertRaisesRegex(NovaError, "nodes exceed the limit of 1"):
            execute_module(
                module, "main", {}, {"condition": True, "x": 7},
                limits=Limits(max_nodes_per_graph=1),
            )

    def test_conditional_region_depth_limit_is_enforced(self):
        allowed = _nested_depth_module(15)  # main plus 15 nested region edges = 16 levels
        expected = {"answer": 7}
        self.assertEqual(execute_module(allowed, "main", {}, {"condition": True, "x": 7}), expected)
        self.assertEqual(execute_module_compiled(allowed, "main", {}, {"condition": True, "x": 7}), expected)
        too_deep = _nested_depth_module(16)
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "nesting exceeds 16 levels"):
                execute(too_deep, "main", {}, {"condition": True, "x": 7})

    def test_browser_rejects_recursive_conditional_region_references(self):
        if not NODE:
            self.skipTest("node is not installed")
        module = _nested_depth_module(1)
        receipt = make_receipt(module, "main", {"condition": True, "x": 7})
        nested = next(g for g in receipt["module"]["graphs"] if g["name"] == "region_0")
        operation = next(n for n in nested["nodes"] if n["op"] == "core.region.if")
        operation["attributes"]["else"] = "region_0"
        receipt["digests"]["module"] = digest(receipt["module"])
        self.assertEqual(run_js({"cycle": receipt}), {"cycle": "failed"})

    def test_browser_enforces_conditional_region_depth_limit(self):
        if not NODE:
            self.skipTest("node is not installed")
        receipt = make_receipt(_nested_depth_module(15), "main", {"condition": True, "x": 7})
        receipt["module"] = _nested_depth_module(16)
        receipt["digests"]["module"] = digest(receipt["module"])
        self.assertEqual(run_js({"too_deep": receipt}), {"too_deep": "failed"})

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
    def test_wasm_executes_conditional_region_lazily(self):
        module = parse_text(DANGEROUS_SOURCE)
        selected = {"condition": True, "x": 40}
        self.assertEqual(execute_module_wasm(module, "main", {}, selected),
                         execute_module(module, "main", {}, selected))
        self.assertEqual(execute_module_wasm(module, "main", {}, selected), {"answer": 41})

        unselected = {"condition": False, "x": 40}
        with self.assertRaisesRegex(NovaError, "division by zero"):
            execute_module(module, "main", {}, unselected)
        with self.assertRaisesRegex(NovaError, "division by zero"):
            execute_module_wasm(module, "main", {}, unselected)


if __name__ == "__main__":
    unittest.main()
