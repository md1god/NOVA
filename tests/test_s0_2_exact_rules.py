import unittest

from nova.core import Budget, default_graph_name, execute_module, load_module, validate_module
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.receipt import FORMAT, FORMAT_V2, FORMAT_V3, canonical, digest, make_receipt, verify_receipt
from nova.text import parse_text


class CanonicalJsonRulesTests(unittest.TestCase):
    def test_canonical_sorts_keys_and_has_no_whitespace(self):
        self.assertEqual(canonical({"b": 1, "a": 2}), '{"a":2,"b":1}')

    def test_canonical_rejects_non_finite_numbers(self):
        with self.assertRaises(NovaError):
            canonical(float("nan"))
        with self.assertRaises(NovaError):
            canonical(float("inf"))


class LoadAndValidationRulesTests(unittest.TestCase):
    def test_duplicate_json_key_rejected(self):
        with self.assertRaisesRegex(NovaError, "Duplicate JSON object key"):
            load_module('{"format":"nova.graph/0.1","module":"m","graphs":[],"graphs":[]}')

    def test_unknown_module_field_rejected(self):
        module = {"format": "nova.graph/0.1", "module": "m", "graphs": [
            {"name": "main", "nodes": [{"id": "x", "op": "core.input", "version": 1,
                                         "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}}],
             "outputs": {"x": "x.value"}}], "extra": 1}
        with self.assertRaisesRegex(NovaError, "unknown field"):
            validate_module(module)

    def test_default_graph_name_prefers_main_else_first(self):
        self.assertEqual(default_graph_name(["a", "main"]), "main")
        self.assertEqual(default_graph_name(["first", "second"]), "first")

    def test_execute_without_graph_name_selects_main_else_first_graph(self):
        def const_module(names):
            return {"format": "nova.graph/0.1", "module": "m", "graphs": [
                {"name": name, "nodes": [
                    {"id": "x", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": index + 1}},
                ], "outputs": {"x": "x.value"}}
                for index, name in enumerate(names)
            ]}
        with_main = const_module(["first", "main"])
        self.assertEqual(execute_module(with_main), {"x": 2})
        self.assertEqual(execute_module(with_main, graph_name="first"), {"x": 1})
        first_only = const_module(["first", "second"])
        self.assertEqual(execute_module(first_only), {"x": 1})
        with self.assertRaisesRegex(NovaError, "Unknown graph 'missing'"):
            execute_module(first_only, graph_name="missing")

    def test_duplicate_graph_names_are_rejected(self):
        module = {"format": "nova.graph/0.1", "module": "m", "graphs": [
            {"name": "main", "nodes": [], "outputs": {}},
            {"name": "main", "nodes": [], "outputs": {}},
        ]}
        with self.assertRaisesRegex(NovaError, "Duplicate graph"):
            validate_module(module)

    def test_duplicate_node_ids_are_rejected(self):
        module = parse_text("""module m
graph main {
  a: i32 = const 1
  a: i32 = const 2
  out a = a
}
""")
        with self.assertRaisesRegex(NovaError, "duplicate node id"):
            validate_module(module)

    def test_unknown_node_field_is_rejected(self):
        module = {"format": "nova.graph/0.1", "module": "m", "graphs": [
            {"name": "main", "nodes": [
                {"id": "x", "op": "core.const", "version": 1, "inputs": {},
                 "outputs": {"value": "i32"}, "attributes": {"value": 1}, "extra": True},
            ], "outputs": {"x": "x.value"}},
        ]}
        with self.assertRaisesRegex(NovaError, "unknown field"):
            validate_module(module)

    def test_dependency_cycle_is_rejected(self):
        module = {"format": "nova.graph/0.1", "module": "m", "graphs": [
            {"name": "main", "nodes": [
                {"id": "a", "op": "core.i32.add.checked", "version": 1,
                 "inputs": {"left": "b.value", "right": "b.value"},
                 "outputs": {"value": "i32"}, "attributes": {}},
                {"id": "b", "op": "core.i32.add.checked", "version": 1,
                 "inputs": {"left": "a.value", "right": "a.value"},
                 "outputs": {"value": "i32"}, "attributes": {}},
            ], "outputs": {"a": "a.value"}},
        ]}
        with self.assertRaisesRegex(NovaError, "cycle"):
            validate_module(module)


class InputBindingRulesTests(unittest.TestCase):
    def module(self):
        return parse_text("""module m
graph main {
  input x: i32
  out x = x
}
""")

    def test_missing_input_is_rejected(self):
        with self.assertRaisesRegex(NovaError, "missing input value"):
            execute_module(self.module())

    def test_unknown_input_is_rejected(self):
        with self.assertRaisesRegex(NovaError, "unknown input 'y'"):
            execute_module(self.module(), inputs={"x": 1, "y": 2})

    def test_mistyped_input_is_rejected(self):
        with self.assertRaisesRegex(NovaError, "input must be i32"):
            execute_module(self.module(), inputs={"x": True})
        with self.assertRaisesRegex(NovaError, "input must be i32"):
            execute_module(self.module(), inputs={"x": 2**31})

    def test_non_finite_float_input_is_rejected(self):
        module = parse_text("""module m
graph main {
  input x: f64
  out x = x
}
""")
        with self.assertRaises(NovaError):
            execute_module(module, inputs={"x": float("nan")})
        with self.assertRaises(NovaError):
            execute_module(module, inputs={"x": float("inf")})


class ControlFlowRulesTests(unittest.TestCase):
    def test_loop_limit_is_fail_closed_after_max_state_advances(self):
        module = parse_text("""module m
graph step {
  input i: i32
  one: i32 = const 1
  next: i32 = core.i32.add.checked(left: i, right: one)
  cont: bool = const true
  out continue = cont
  out next_i = next
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 2, @result: i)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "iteration limit of 2 reached while the loop still continues"):
            execute_module(module)

    def test_loop_zero_advances_succeeds_when_condition_false(self):
        module = parse_text("""module m
graph step {
  input i: i32
  cont: bool = const false
  out continue = cont
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 1, @result: i)
  out r = r
}
""")
        self.assertEqual(execute_module(module), {"r": 0})

    def test_region_executes_only_selected_branch_but_validates_both(self):
        module = parse_text("""module m
graph bad {
  input x: i32
  zero: i32 = const 0
  boom: i32 = core.i32.div.checked(left: x, right: zero)
  out value = boom
}
graph ok {
  input x: i32
  out value = x
}
graph main {
  input x: i32
  cond: bool = const false
  r: i32 = core.region.if(condition: cond, x: x, @then: bad, @else: ok)
  out r = r
}
""")
        # unselected bad branch is not executed
        self.assertEqual(execute_module(module, inputs={"x": 5}), {"r": 5})

    def test_region_static_validation_rejects_malformed_unselected_branch(self):
        module = parse_text("""module m
graph bad {
  input x: i32
  out value = x
  out extra = x
}
graph ok {
  input x: i32
  out value = x
}
graph main {
  input x: i32
  cond: bool = const true
  r: i32 = core.region.if(condition: cond, x: x, @then: ok, @else: bad)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "exactly one output"):
            validate_module(module)

    def test_region_input_names_and_types_must_match_conditional_arguments(self):
        module = parse_text("""module m
graph bad {
  input z: i32
  out value = z
}
graph ok {
  input x: i32
  out value = x
}
graph main {
  input x: i32
  cond: bool = const true
  r: i32 = core.region.if(condition: cond, x: x, @then: bad, @else: ok)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "must match the conditional arguments by name and type"):
            validate_module(module)

    def test_regions_must_return_the_same_scalar_type(self):
        module = {
            "format": "nova.graph/0.1", "module": "m", "graphs": [
                {"name": "left", "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                ], "outputs": {"value": "x.value"}},
                {"name": "right", "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "flag", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": False}},
                ], "outputs": {"value": "flag.value"}},
                {"name": "main", "nodes": [
                    {"id": "x", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "c", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    {"id": "r", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "c.value", "x": "x.value"},
                     "outputs": {"value": "i32"}, "attributes": {"then": "left", "else": "right"}},
                ], "outputs": {"r": "r.value"}},
            ],
        }
        with self.assertRaisesRegex(NovaError, "must return the same type"):
            validate_module(module)

    def test_loop_body_must_declare_continue(self):
        module = parse_text("""module m
graph step {
  input i: i32
  out next_i = i
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 1, @result: i)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "body must output continue"):
            validate_module(module)

    def test_loop_result_must_name_a_state_variable(self):
        module = parse_text("""module m
graph step {
  input i: i32
  cont: bool = const false
  out continue = cont
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 1, @result: missing)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "result must name a state variable"):
            validate_module(module)

    def test_conditional_region_rejects_capabilities_and_effects(self):
        module = parse_text("""module m
graph bad {
  capability log: Trace.Write
  input x: i32
  t: i32 = core.i32.trace(value: x) using log
  out value = t
}
graph ok {
  input x: i32
  out value = x
}
graph main {
  capability log: Trace.Write
  input x: i32
  cond: bool = const true
  r: i32 = core.region.if(condition: cond, x: x, @then: bad, @else: ok)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "may not declare capabilities"):
            validate_module(module)


class BudgetErrorRulesTests(unittest.TestCase):
    def test_step_budget_error_has_structured_machine_fields(self):
        module = parse_text("""module m
 graph main {
  x: i32 = const 1
  out x = x
}
""")
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_steps=0))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.STEP_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.to_dict()["code"], "nova.resource.step_budget_exceeded")
        self.assertIsInstance(err.to_dict()["payload"], dict)

    def test_step_budget_fails_closed(self):
        module = parse_text("""module m
graph main {
  input x: i32
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out y = y
}
""")
        with self.assertRaisesRegex(NovaError, "step budget of 1 exceeded"):
            execute_module(module, inputs={"x": 1}, budget=Budget(max_steps=1))


class ReceiptSerializationRulesTests(unittest.TestCase):
    def test_receipt_v1_digests_cover_module_inputs_result(self):
        module = parse_text("""module m
graph main {
  input x: i32
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out y = y
}
""")
        r = make_receipt(module, inputs={"x": 1})
        self.assertEqual(r["format"], FORMAT)
        self.assertEqual(set(r["digests"]), {"module", "inputs", "result"})
        self.assertEqual(r["digests"]["module"], digest(r["module"]))
        self.assertEqual(verify_receipt(r), [])

    def test_receipt_verify_fails_closed_on_unknown_field(self):
        module = parse_text("""module m
graph main {
  x: i32 = const 1
  out x = x
}
""")
        r = make_receipt(module)
        r["oops"] = True
        self.assertEqual(verify_receipt(r), ["Unknown receipt field 'oops'."])


class ControlFlowMismatchRulesTests(unittest.TestCase):
    def test_loop_max_iters_zero_is_rejected(self):
        # Mismatch: RFC discusses N=0 pre-test case; implementation requires max_iters >= 1.
        module = parse_text("""module m
graph step {
  input i: i32
  cont: bool = const false
  out continue = cont
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 0, @result: i)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "max_iters must be an integer from 1 to 1000000000"):
            validate_module(module)

    def test_nested_loops_are_rejected(self):
        module = parse_text("""module m
graph inner {
  input i: i32
  cont: bool = const false
  out continue = cont
}
graph body {
  input i: i32
  r: i32 = core.loop.fold(i: i, @body: inner, @max_iters: 1, @result: i)
  cont: bool = const false
  out continue = cont
  out next_i = r
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: body, @max_iters: 1, @result: i)
  out r = r
}
""")
        with self.assertRaisesRegex(NovaError, "loops cannot be nested"):
            validate_module(module)

    def test_recursive_region_cycle_is_rejected(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "m",
            "graphs": [
                {"name": "self", "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "c", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    {"id": "r", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "c.value", "x": "x.value"}, "outputs": {"value": "i32"},
                     "attributes": {"then": "self", "else": "self"}},
                ], "outputs": {"value": "r.value"}},
                {"name": "main", "nodes": [
                    {"id": "x", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                ], "outputs": {"x": "x.value"}},
            ],
        }
        with self.assertRaisesRegex(NovaError, "recursive conditional-region graph reference cycle"):
            validate_module(module)


class BudgetAndErrorContractRulesTests(unittest.TestCase):
    def test_iteration_limit_error_has_structured_fields(self):
        module = parse_text("""module m
graph step {
  input i: i32
  cont: bool = const true
  out continue = cont
}
graph main {
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, @body: step, @max_iters: 1, @result: i)
  out r = r
}
""")
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.ITERATION_LIMIT_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.payload, {"where": "Node r", "limit": 1, "kind": "iteration_limit"})

    def test_work_budget_error_has_structured_fields(self):
        module = parse_text("""module m
graph main {
  a: i32 = const 1
  b: i32 = const 2
  out a = a
  out b = b
}
""")
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_work=1))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.WORK_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.payload["kind"], "work")

    def test_memory_budget_error_has_structured_fields(self):
        module = parse_text("""module m
graph main {
  a: i32 = const 1
  b: i32 = const 2
  out a = a
  out b = b
}
""")
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_cells=1))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.CELL_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.payload["kind"], "cells")

    def test_cancellation_is_structured_and_shared_by_python_backends(self):
        from nova.pybackend import execute_module_compiled

        module = parse_text("""module m
graph main {
  x: i32 = const 1
  out x = x
}
""")
        for fn in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                fn(module, cancelled=lambda: True)
            err = ctx.exception
            self.assertEqual((err.code, err.category), (ErrorCode.CANCELLED, ErrorCategory.CANCELLATION))
            self.assertEqual(err.payload, {"where": "Node x"})

    def test_overflow_is_structured_and_shared_by_python_backends(self):
        from nova.pybackend import execute_module_compiled

        module = parse_text("""module m
graph main {
  x: i32 = const 2147483647
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out y = y
}
""")
        for fn in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                fn(module)
            err = ctx.exception
            self.assertEqual((err.code, err.category), (ErrorCode.OVERFLOW, ErrorCategory.EXECUTION))
            self.assertEqual(err.payload["op"], "core.i32.add.checked")

    def test_divide_by_zero_is_structured_and_shared_by_python_backends(self):
        from nova.pybackend import execute_module_compiled

        module = parse_text("""module m
graph main {
  a: i32 = const 1
  b: i32 = const 0
  c: i32 = core.i32.div.checked(left: a, right: b)
  out c = c
}
""")
        for fn in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                fn(module)
            err = ctx.exception
            self.assertEqual((err.code, err.category), (ErrorCode.DIVIDE_BY_ZERO, ErrorCategory.EXECUTION))
            self.assertEqual(err.payload["op"], "i32.div")


class AdditionalControlFlowRegressionTests(unittest.TestCase):
    def test_loop_carries_forward_state_without_next_output(self):
        module = parse_text("""module m
graph step {
  input i: i32
  input j: i32
  one: i32 = const 1
  next_i: i32 = core.i32.add.checked(left: i, right: one)
  cont: bool = core.i32.lt(left: i, right: one)
  out continue = cont
  out next_i = next_i
}
graph main {
  zero: i32 = const 0
  seven: i32 = const 7
  result: i32 = core.loop.fold(i: zero, j: seven, @body: step, @max_iters: 2, @result: j)
  out result = result
}
""")
        self.assertEqual(execute_module(module), {"result": 7})

    def test_selected_conditional_region_error_propagates(self):
        module = parse_text("""module m
graph bad {
  input x: i32
  zero: i32 = const 0
  result: i32 = core.i32.div.checked(left: x, right: zero)
  out value = result
}
graph ok {
  input x: i32
  out value = x
}
graph main {
  input x: i32
  cond: bool = const true
  result: i32 = core.region.if(condition: cond, x: x, @then: bad, @else: ok)
  out result = result
}
""")
        with self.assertRaisesRegex(NovaError, "division by zero"):
            execute_module(module, inputs={"x": 5})




if __name__ == "__main__":
    unittest.main()
