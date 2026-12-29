"""Semantic rules for NOVA v0.1 (U1-2): control flow, functions/composition, modules,
typed errors, memory/value semantics, and determinism.

These tests pin observable behavior described in docs/design/semantic-rules.md.
"""
import unittest

from nova.core import (
    Budget,
    Limits,
    NovaError,
    default_graph_name,
    execute_module,
    validate_module,
)
from nova.errors import ErrorCategory, ErrorCode, hint_for_code


def _graph(nodes, outputs, **extra):
    g = {"name": "main", "nodes": nodes, "outputs": outputs}
    g.update(extra)
    return {"format": "nova.graph/0.1", "graphs": [g]}


def _node(nid, op, out_type, inputs=None, attrs=None):
    n = {"id": nid, "op": op, "version": 1,
         "inputs": {k: v + ".value" for k, v in (inputs or {}).items()},
         "outputs": {"value": out_type}}
    if attrs:
        n["attributes"] = attrs
    return n


class ModulesAndCompositionTests(unittest.TestCase):
    def test_module_schema_is_closed(self):
        module = _graph([_node("c", "core.const", "i32", attrs={"value": 1})], {"out": "c.value"})
        module["extra"] = True
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.VALIDATION_ERROR)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)

    def test_default_graph_is_main_else_first(self):
        self.assertEqual(default_graph_name(["z", "main", "a"]), "main")
        self.assertEqual(default_graph_name(["first", "second"]), "first")

    def test_no_first_class_function_call_op(self):
        # NOVA v0.1 has no user-defined function call op; unknown ops fail closed.
        module = _graph([
            _node("a", "core.const", "i32", attrs={"value": 1}),
            {"id": "c", "op": "core.call", "version": 1,
             "inputs": {"arg": "a.value"}, "outputs": {"value": "i32"}, "attributes": {"target": "f"}},
        ], {"out": "c.value"})
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertIn("unknown operation", str(ctx.exception).lower())


class ControlFlowTests(unittest.TestCase):
    def test_region_if_executes_only_selected_branch(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "then_g", "nodes": [_node("x", "core.input", "i32"), _node("one", "core.const", "i32", attrs={"value": 1}),
                                              _node("r", "core.i32.add.checked", "i32", {"left": "x", "right": "one"})],
                 "outputs": {"value": "r.value"}},
                {"name": "else_g", "nodes": [_node("x", "core.input", "i32"), _node("two", "core.const", "i32", attrs={"value": 2}),
                                              _node("r", "core.i32.add.checked", "i32", {"left": "x", "right": "two"})],
                 "outputs": {"value": "r.value"}},
                {"name": "main", "nodes": [
                    _node("cond", "core.input", "bool"),
                    _node("v", "core.input", "i32"),
                    {"id": "pick", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "cond.value", "x": "v.value"},
                     "outputs": {"value": "i32"}, "attributes": {"then": "then_g", "else": "else_g"}},
                ], "outputs": {"out": "pick.value"}},
            ],
        }
        self.assertEqual(execute_module(module, inputs={"cond": True, "v": 10})["out"], 11)
        self.assertEqual(execute_module(module, inputs={"cond": False, "v": 10})["out"], 12)

    def test_region_rejects_recursive_graph_reference(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "loopg", "nodes": [
                    _node("c", "core.input", "bool"),
                    {"id": "r", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "c.value", "c": "c.value"},
                     "outputs": {"value": "bool"}, "attributes": {"then": "loopg", "else": "loopg"}},
                ], "outputs": {"value": "r.value"}},
                {"name": "main", "nodes": [_node("x", "core.const", "bool", attrs={"value": True})],
                 "outputs": {"out": "x.value"}},
            ],
        }
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertIn("recursive", str(ctx.exception).lower())

    def test_loop_fold_carries_state_and_terminates(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "body", "nodes": [
                    _node("n", "core.input", "i32"),
                    _node("acc", "core.input", "i32"),
                    _node("one", "core.const", "i32", attrs={"value": 1}),
                    _node("limit", "core.const", "i32", attrs={"value": 5}),
                    _node("n2", "core.i32.add.checked", "i32", {"left": "n", "right": "one"}),
                    _node("acc2", "core.i32.add.checked", "i32", {"left": "acc", "right": "n"}),
                    _node("cont", "core.i32.lt", "bool", {"left": "n", "right": "limit"}),
                ], "outputs": {"continue": "cont.value", "next_n": "n2.value", "next_acc": "acc2.value"}},
                {"name": "main", "nodes": [
                    _node("n0", "core.const", "i32", attrs={"value": 0}),
                    _node("a0", "core.const", "i32", attrs={"value": 0}),
                    {"id": "loop", "op": "core.loop.fold", "version": 1,
                     "inputs": {"n": "n0.value", "acc": "a0.value"},
                     "outputs": {"value": "i32"},
                     "attributes": {"body": "body", "max_iters": 10, "result": "acc"}},
                ], "outputs": {"out": "loop.value"}},
            ],
        }
        # n=0..4 accumulate into acc (0+1+2+3+4=10); returns when cont (n < 5) is false at n==5.
        self.assertEqual(execute_module(module)["out"], 10)

    def test_loop_iteration_limit_is_typed_resource_error(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "body", "nodes": [
                    _node("n", "core.input", "i32"),
                    _node("one", "core.const", "i32", attrs={"value": 1}),
                    _node("n2", "core.i32.add.checked", "i32", {"left": "n", "right": "one"}),
                    _node("cont", "core.const", "bool", attrs={"value": True}),
                ], "outputs": {"continue": "cont.value", "next_n": "n2.value"}},
                {"name": "main", "nodes": [
                    _node("n0", "core.const", "i32", attrs={"value": 0}),
                    {"id": "loop", "op": "core.loop.fold", "version": 1,
                     "inputs": {"n": "n0.value"}, "outputs": {"value": "i32"},
                     "attributes": {"body": "body", "max_iters": 3, "result": "n"}},
                ], "outputs": {"out": "loop.value"}},
            ],
        }
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.ITERATION_LIMIT_EXCEEDED)
        self.assertEqual(ctx.exception.category, ErrorCategory.RESOURCE)

    def test_cycle_is_rejected(self):
        module = _graph([
            {"id": "a", "op": "core.i32.add.checked", "version": 1,
             "inputs": {"left": "b.value", "right": "b.value"}, "outputs": {"value": "i32"}},
            {"id": "b", "op": "core.i32.add.checked", "version": 1,
             "inputs": {"left": "a.value", "right": "a.value"}, "outputs": {"value": "i32"}},
        ], {"out": "a.value"})
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertIn("cycle", str(ctx.exception).lower())


class TypedErrorTests(unittest.TestCase):
    def test_nova_error_shape_is_stable(self):
        err = NovaError("boom", code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION,
                        payload={"field": "x"})
        d = err.to_dict()
        self.assertEqual(d["code"], "nova.validation.invalid_input")
        self.assertEqual(d["category"], "validation")
        self.assertEqual(d["message"], "boom")
        self.assertEqual(d["payload"], {"field": "x"})
        self.assertIsInstance(hint_for_code(ErrorCode.INVALID_INPUT), str)

    def test_runtime_divide_by_zero_is_typed(self):
        module = _graph([
            _node("a", "core.const", "i32", attrs={"value": 1}),
            _node("b", "core.const", "i32", attrs={"value": 0}),
            _node("q", "core.i32.div.checked", "i32", {"left": "a", "right": "b"}),
        ], {"out": "q.value"})
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.DIVIDE_BY_ZERO)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)
        self.assertEqual(ctx.exception.payload.get("where"), "Node q")

    def test_budget_exceeded_is_typed_resource_error(self):
        module = _graph([
            _node("a", "core.const", "i32", attrs={"value": 1}),
            _node("b", "core.const", "i32", attrs={"value": 2}),
            _node("s", "core.i32.add.checked", "i32", {"left": "a", "right": "b"}),
        ], {"out": "s.value"})
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_steps=1))
        self.assertEqual(ctx.exception.code, ErrorCode.STEP_BUDGET_EXCEEDED)
        self.assertEqual(ctx.exception.category, ErrorCategory.RESOURCE)


class MemoryAndDeterminismTests(unittest.TestCase):
    def test_arrays_are_immutable_values(self):
        module = _graph([
            _node("arr", "core.const", "f64[]", attrs={"value": [1.0, 2.0]}),
            _node("x", "core.const", "f64", attrs={"value": 3.0}),
            _node("app", "core.f64a.append", "f64[]", {"array": "arr", "value": "x"}),
            _node("len_orig", "core.f64a.len", "i32", {"array": "arr"}),
            _node("len_new", "core.f64a.len", "i32", {"array": "app"}),
        ], {"orig": "len_orig.value", "new": "len_new.value"})
        out = execute_module(module)
        # Original value remains unchanged; append produces a new value.
        self.assertEqual(out["orig"], 2)
        self.assertEqual(out["new"], 3)

    def test_execution_is_deterministic_and_ordered(self):
        # Both deps ready at once -> tie-break by node id (a before z) gives stable order.
        module = _graph([
            _node("z", "core.const", "i32", attrs={"value": 2}),
            _node("a", "core.const", "i32", attrs={"value": 1}),
            _node("sum", "core.i32.add.checked", "i32", {"left": "a", "right": "z"}),
        ], {"out": "sum.value"})
        trace1, trace2 = [], []
        out1 = execute_module(module, node_trace=trace1)
        out2 = execute_module(module, node_trace=trace2)
        self.assertEqual(out1, out2)
        self.assertEqual([t[0] for t in trace1], ["a", "z", "sum"])
        self.assertEqual(trace1, trace2)


if __name__ == "__main__":
    unittest.main()

