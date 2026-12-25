import unittest

from nova.core import (
    Budget,
    Capability,
    ErrorCategory,
    ErrorCode,
    NovaError,
    execute_module,
)
from nova.pybackend import execute_module_compiled


def _const_i32(name, value):
    return {
        "id": name,
        "op": "core.const",
        "version": 1,
        "inputs": {},
        "outputs": {"value": "i32"},
        "attributes": {"value": value},
    }


def _add(name, left, right):
    return {
        "id": name,
        "op": "core.i32.add.checked",
        "version": 1,
        "inputs": {"left": f"{left}.value", "right": f"{right}.value"},
        "outputs": {"value": "i32"},
        "attributes": {},
    }


def _module(nodes, *, outputs=None, requires=None, ensures=None, capabilities=None):
    graph = {
        "name": "main",
        "nodes": nodes,
        "outputs": outputs or {"out": f"{nodes[-1]['id']}.value"},
    }
    if requires:
        graph["requires"] = requires
    if ensures:
        graph["ensures"] = ensures
    if capabilities:
        graph["capabilities"] = capabilities
    return {"format": "nova.graph/0.1", "graphs": [graph]}


class NovaErrorStructureTests(unittest.TestCase):
    def test_str_is_human_message(self):
        err = NovaError("boom", code=ErrorCode.EXECUTION_ERROR, category=ErrorCategory.EXECUTION, payload={"where": "x"})
        self.assertEqual(str(err), "boom")
        self.assertIn("boom", repr(err))

    def test_to_dict_has_fixed_fields(self):
        err = NovaError("boom", code=ErrorCode.DIVIDE_BY_ZERO, category=ErrorCategory.EXECUTION, payload={"where": "Node n"})
        self.assertEqual(
            err.to_dict(),
            {"code": "nova.execution.divide_by_zero", "category": "execution", "message": "boom", "payload": {"where": "Node n"}},
        )

    def test_default_payload_is_dict(self):
        err = NovaError("oops")
        self.assertEqual(err.payload, {})
        self.assertIsInstance(err.to_dict()["payload"], dict)


class BudgetSafePointTests(unittest.TestCase):
    def test_step_budget_exceeded_has_code(self):
        module = _module([_const_i32("a", 1), _const_i32("b", 2), _add("s", "a", "b")])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_steps=2))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.STEP_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.payload["kind"], "steps")

    def test_work_budget_exceeded_has_code(self):
        module = _module([_const_i32("a", 1), _const_i32("b", 2), _add("s", "a", "b")])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_work=2))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.WORK_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)

    def test_cell_budget_exceeded_has_code(self):
        module = _module([_const_i32("a", 1), _const_i32("b", 2), _add("s", "a", "b")])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, budget=Budget(max_cells=2))
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.CELL_BUDGET_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertEqual(err.payload["kind"], "cells")

    def test_iteration_limit_has_resource_code(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {
                    "name": "body",
                    "nodes": [
                        {"id": "i", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                        {"id": "t", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": True}},
                        {"id": "one", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                        {"id": "next_i", "op": "core.i32.add.wrapping", "version": 1, "inputs": {"left": "i.value", "right": "one.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                    ],
                    "outputs": {"continue": "t.value", "next_i": "next_i.value"},
                },
                {
                    "name": "main",
                    "nodes": [
                        _const_i32("i0", 0),
                        {"id": "loop", "op": "core.loop.fold", "version": 1, "inputs": {"i": "i0.value"}, "outputs": {"value": "i32"}, "attributes": {"body": "body", "max_iters": 3, "result": "i"}},
                    ],
                    "outputs": {"out": "loop.value"},
                },
            ],
        }
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.ITERATION_LIMIT_EXCEEDED)
        self.assertEqual(err.category, ErrorCategory.RESOURCE)
        self.assertIn("iteration limit", str(err))


class CancellationSafePointTests(unittest.TestCase):
    def test_cancel_before_node(self):
        module = _module([_const_i32("a", 1), _const_i32("b", 2), _add("s", "a", "b")])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, cancelled=lambda: True)
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.CANCELLED)
        self.assertEqual(err.category, ErrorCategory.CANCELLATION)

    def test_cancel_during_loop_is_safe_point(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {
                    "name": "body",
                    "nodes": [
                        {"id": "i", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                        {"id": "t", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": True}},
                        {"id": "one", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                        {"id": "next_i", "op": "core.i32.add.wrapping", "version": 1, "inputs": {"left": "i.value", "right": "one.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                    ],
                    "outputs": {"continue": "t.value", "next_i": "next_i.value"},
                },
                {
                    "name": "main",
                    "nodes": [
                        _const_i32("i0", 0),
                        {"id": "loop", "op": "core.loop.fold", "version": 1, "inputs": {"i": "i0.value"}, "outputs": {"value": "i32"}, "attributes": {"body": "body", "max_iters": 1000000, "result": "i"}},
                    ],
                    "outputs": {"out": "loop.value"},
                },
            ],
        }
        calls = {"n": 0}

        def cancelled():
            calls["n"] += 1
            return calls["n"] > 10

        with self.assertRaises(NovaError) as ctx:
            execute_module(module, cancelled=cancelled)
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.CANCELLED)
        self.assertEqual(err.category, ErrorCategory.CANCELLATION)
        self.assertIn("cancelled", str(err))


class ErrorCodeSurfaceTests(unittest.TestCase):
    def test_divide_by_zero_code(self):
        module = _module([
            _const_i32("a", 1),
            _const_i32("b", 0),
            {"id": "q", "op": "core.i32.div.checked", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "i32"}, "attributes": {}},
        ])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.DIVIDE_BY_ZERO)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)

    def test_overflow_code(self):
        module = _module([
            _const_i32("a", 2_147_483_647),
            _const_i32("b", 1),
            _add("s", "a", "b"),
        ])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.OVERFLOW)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)

    def test_precondition_failed_code(self):
        module = _module([
            {"id": "c", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": False}},
        ], outputs={"out": "c.value"}, requires=["c"])
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.PRECONDITION_FAILED)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)

    def test_capability_missing_code(self):
        module = _module([
            _const_i32("v", 7),
            {"id": "t", "op": "core.i32.trace", "version": 1, "inputs": {"value": "v.value"}, "outputs": {"value": "i32"}, "attributes": {}, "capability": "cap"},
        ], capabilities={"cap": "Trace.Write"})
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)
        self.assertEqual(ctx.exception.category, ErrorCategory.CAPABILITY)

    def test_capability_revoked_code(self):
        module = _module([
            _const_i32("v", 7),
            {"id": "t", "op": "core.i32.trace", "version": 1, "inputs": {"value": "v.value"}, "outputs": {"value": "i32"}, "attributes": {}, "capability": "cap"},
        ], capabilities={"cap": "Trace.Write"})
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, capabilities={"cap": Capability("Trace.Write", revoked=True)})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_REVOKED)


class PythonBackendErrorCodeTests(unittest.TestCase):
    def test_compiled_backend_surfaces_overflow_code(self):
        module = _module([
            _const_i32("a", 2_147_483_647),
            _const_i32("b", 1),
            _add("s", "a", "b"),
        ])
        with self.assertRaises(NovaError) as ctx:
            execute_module_compiled(module)
        self.assertEqual(ctx.exception.code, ErrorCode.OVERFLOW)

    def test_compiled_backend_surfaces_precondition_code(self):
        module = _module([
            {"id": "c", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": False}},
        ], outputs={"out": "c.value"}, requires=["c"])
        with self.assertRaises(NovaError) as ctx:
            execute_module_compiled(module)
        self.assertEqual(ctx.exception.code, ErrorCode.PRECONDITION_FAILED)

    def test_compiled_backend_surfaces_capability_code(self):
        module = _module([
            _const_i32("v", 7),
            {"id": "t", "op": "core.i32.trace", "version": 1, "inputs": {"value": "v.value"}, "outputs": {"value": "i32"}, "attributes": {}, "capability": "cap"},
        ], capabilities={"cap": "Trace.Write"})
        with self.assertRaises(NovaError) as ctx:
            execute_module_compiled(module)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_compiled_backend_surfaces_iteration_limit_code(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {
                    "name": "body",
                    "nodes": [
                        {"id": "i", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                        {"id": "t", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {"value": True}},
                        {"id": "one", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                        {"id": "next_i", "op": "core.i32.add.wrapping", "version": 1, "inputs": {"left": "i.value", "right": "one.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                    ],
                    "outputs": {"continue": "t.value", "next_i": "next_i.value"},
                },
                {
                    "name": "main",
                    "nodes": [
                        _const_i32("i0", 0),
                        {"id": "loop", "op": "core.loop.fold", "version": 1, "inputs": {"i": "i0.value"}, "outputs": {"value": "i32"}, "attributes": {"body": "body", "max_iters": 3, "result": "i"}},
                    ],
                    "outputs": {"out": "loop.value"},
                },
            ],
        }
        with self.assertRaises(NovaError) as ctx:
            execute_module_compiled(module)
        self.assertEqual(ctx.exception.code, ErrorCode.ITERATION_LIMIT_EXCEEDED)


class CompiledBackendCancellationTests(unittest.TestCase):
    def test_compiled_backend_matches_interpreter_cancellation_error(self):
        module = _module([_const_i32("first", 1), _const_i32("second", 2)])
        outcomes = []
        for runner in (execute_module, execute_module_compiled):
            calls = [0]

            def cancelled():
                calls[0] += 1
                return calls[0] >= 2

            with self.assertRaises(NovaError) as ctx:
                runner(module, cancelled=cancelled)
            outcomes.append(ctx.exception.to_dict())
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0]["code"], ErrorCode.CANCELLED)
        self.assertEqual(outcomes[0]["category"], ErrorCategory.CANCELLATION)
        self.assertEqual(outcomes[0]["payload"], {"where": "Node second"})

    def test_compiled_backend_checks_cancellation_inside_selected_region(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "then_region", "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                ], "outputs": {"value": "x.value"}},
                {"name": "else_region", "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                ], "outputs": {"value": "x.value"}},
                {"name": "main", "nodes": [
                    {"id": "condition", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    _const_i32("value", 7),
                    {"id": "choose", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "condition.value", "x": "value.value"},
                     "outputs": {"value": "i32"}, "attributes": {
                         "then": "then_region", "else": "else_region"}},
                ], "outputs": {"out": "choose.value"}},
            ],
        }
        outcomes = []
        for runner in (execute_module, execute_module_compiled):
            calls = [0]

            def cancelled():
                calls[0] += 1
                return calls[0] >= 4

            with self.assertRaises(NovaError) as ctx:
                runner(module, cancelled=cancelled)
            outcomes.append(ctx.exception.to_dict())
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0]["code"], ErrorCode.CANCELLED)
        self.assertEqual(outcomes[0]["payload"], {"where": "Node x"})

    def test_compiled_backend_checks_cancellation_inside_loop_body(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {
                    "name": "body",
                    "nodes": [
                        {"id": "i", "op": "core.input", "version": 1, "inputs": {},
                         "outputs": {"value": "i32"}, "attributes": {}},
                        {"id": "keep", "op": "core.const", "version": 1, "inputs": {},
                         "outputs": {"value": "bool"}, "attributes": {"value": True}},
                        {"id": "one", "op": "core.const", "version": 1, "inputs": {},
                         "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                        {"id": "next_i", "op": "core.i32.add.wrapping", "version": 1,
                         "inputs": {"left": "i.value", "right": "one.value"},
                         "outputs": {"value": "i32"}, "attributes": {}},
                    ],
                    "outputs": {"continue": "keep.value", "next_i": "next_i.value"},
                },
                {
                    "name": "main",
                    "nodes": [
                        _const_i32("i0", 0),
                        {"id": "loop", "op": "core.loop.fold", "version": 1,
                         "inputs": {"i": "i0.value"}, "outputs": {"value": "i32"},
                         "attributes": {"body": "body", "max_iters": 10, "result": "i"}},
                    ],
                    "outputs": {"out": "loop.value"},
                },
            ],
        }
        outcomes = []
        for runner in (execute_module, execute_module_compiled):
            calls = [0]

            def cancelled():
                calls[0] += 1
                return calls[0] >= 4

            with self.assertRaises(NovaError) as ctx:
                runner(module, cancelled=cancelled)
            outcomes.append(ctx.exception.to_dict())
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0]["code"], ErrorCode.CANCELLED)
        self.assertEqual(outcomes[0]["payload"], {"where": "Node i"})


