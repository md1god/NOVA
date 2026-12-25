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


if __name__ == "__main__":
    unittest.main()
