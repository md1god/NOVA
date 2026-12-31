import unittest

from nova import core
from nova.errors import ErrorCode, NovaError
from nova.scheduler import (
    SCHEDULE_FORMAT,
    assert_effect_ordering,
    build_dependency_graph,
    check_effect_ordering,
    parallel_waves,
    schedule_graph,
    schedule_module,
    topological_order,
)


def node(node_id, op="core.const", inputs=None, outputs=None):
    return {
        "id": node_id,
        "op": op,
        "inputs": inputs or {},
        "outputs": outputs or {"value": "i32"},
    }


class DependencyGraphTests(unittest.TestCase):
    def test_build_dependency_graph_tracks_edges_and_unknown_refs(self):
        graph = build_dependency_graph(
            "g",
            [
                node("a"),
                node("b", "core.i32.add.checked", {"left": "a.value", "right": "a.value"}),
                node("c", "core.i32.add.checked", {"left": "b.value", "right": "missing.value"}),
            ],
        )
        self.assertEqual(graph["dependencies"]["b"], {"a"})
        self.assertEqual(graph["dependencies"]["c"], {"b"})
        self.assertEqual(graph["dependents"]["a"], {"b"})
        self.assertEqual(graph["dependents"]["b"], {"c"})
        self.assertEqual(
            graph["unknown_references"],
            [{"node": "c", "input": "right", "ref": "missing.value"}],
        )

    def test_build_dependency_graph_rejects_bad_shapes(self):
        with self.assertRaises(NovaError):
            build_dependency_graph("g", "nope")
        with self.assertRaises(NovaError):
            build_dependency_graph("g", [{"id": "a", "inputs": []}])
        with self.assertRaises(NovaError):
            build_dependency_graph("g", [node("a"), node("a")])


class TopologicalOrderTests(unittest.TestCase):
    def test_topological_order_is_deterministic_and_dependency_aware(self):
        plan = topological_order(
            "g",
            [
                node("z"),
                node("a"),
                node("y", "core.i32.add.checked", {"left": "a.value", "right": "z.value"}),
            ],
        )
        self.assertEqual(plan["order"], ["a", "z", "y"])
        self.assertEqual(plan["dependencies"], {"a": [], "y": ["a", "z"], "z": []})
        self.assertEqual(plan["dependents"], {"a": ["y"], "y": [], "z": ["y"]})

    def test_required_roots_prioritize_precondition_closure(self):
        plan = topological_order(
            "g",
            [
                node("z"),
                node("a"),
                node("pre", "core.bool.const", outputs={"value": "bool"}),
                node("use", "core.bool.not", {"value": "pre.value"}, {"value": "bool"}),
            ],
            required_roots=["use"],
        )
        self.assertEqual(plan["order"][:2], ["pre", "use"])
        self.assertEqual(plan["urgent"], ["pre", "use"])

    def test_cycle_and_unknown_reference_fail_closed(self):
        with self.assertRaises(NovaError) as ctx:
            topological_order(
                "g",
                [
                    node("a", "core.i32.add.checked", {"left": "b.value", "right": "b.value"}),
                    node("b", "core.i32.add.checked", {"left": "a.value", "right": "a.value"}),
                ],
            )
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertIn("cycle", str(ctx.exception))

        with self.assertRaises(NovaError) as ctx:
            topological_order("g", [node("a", "core.i32.add.checked", {"left": "missing.value"})])
        self.assertIn("unknown producer", str(ctx.exception))


class WaveTests(unittest.TestCase):
    def test_parallel_waves_group_independent_nodes(self):
        order = ["a", "b", "c", "d"]
        deps = {"a": set(), "b": set(), "c": {"a", "b"}, "d": {"c"}}
        self.assertEqual(parallel_waves(order, deps), [["a", "b"], ["c"], ["d"]])

    def test_schedule_graph_reports_waves_and_format(self):
        plan = schedule_graph(
            "main",
            [
                node("seed2"),
                node("seed1"),
                node("mid", "core.i32.add.checked", {"left": "seed1.value", "right": "seed2.value"}),
                node("out", "core.i32.add.checked", {"left": "mid.value", "right": "seed1.value"}),
            ],
        )
        self.assertEqual(plan["format"], SCHEDULE_FORMAT)
        self.assertEqual(plan["graph"], "main")
        self.assertEqual(plan["order"], ["seed1", "seed2", "mid", "out"])
        self.assertEqual(plan["waves"], [["seed1", "seed2"], ["mid"], ["out"]])
        self.assertEqual(plan["effect_violations"], [])


class EffectOrderingTests(unittest.TestCase):
    def test_conflicting_same_effect_without_dependency_is_reported(self):
        nodes = [
            node("t1", "core.i32.trace", {"value": "x.value"}),
            node("t2", "core.i32.trace", {"value": "x.value"}),
            node("x"),
        ]
        plan = topological_order("g", nodes)
        by_id = {n["id"]: n for n in nodes}
        deps = {k: set(v) for k, v in plan["dependencies"].items()}
        violations = check_effect_ordering("g", plan["order"], by_id, deps, core.OP_EFFECTS)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0]["effect"], "trace.write")
        self.assertEqual({violations[0]["first"], violations[0]["second"]}, {"t1", "t2"})

    def test_conflicting_same_effect_with_dependency_is_allowed(self):
        nodes = [
            node("x"),
            node("t1", "core.i32.trace", {"value": "x.value"}),
            node("t2", "core.i32.trace", {"value": "t1.value"}),
        ]
        plan = schedule_graph("g", nodes, op_effects=core.OP_EFFECTS)
        self.assertEqual(plan["effect_violations"], [])
        self.assertEqual(plan["effects"], ["trace.write"])
        self.assertEqual(assert_effect_ordering(plan)["order"], ["x", "t1", "t2"])

    def test_different_effect_kinds_do_not_conflict_without_chain(self):
        nodes = [
            node("clk", "core.clock.now_ms", outputs={"value": "u64"}),
            node("rnd", "core.random.u64", outputs={"value": "u64"}),
        ]
        plan = schedule_graph("g", nodes, op_effects=core.OP_EFFECTS)
        self.assertEqual(plan["order"], ["clk", "rnd"])
        self.assertEqual(plan["waves"], [["clk", "rnd"]])
        self.assertEqual(plan["effect_violations"], [])
        self.assertEqual(plan["effects"], ["clock.read", "random.read"])

    def test_schedule_graph_fails_closed_via_assert_helper(self):
        bad = schedule_graph(
            "g",
            [
                node("x"),
                node("t1", "core.i32.trace", {"value": "x.value"}),
                node("t2", "core.i32.trace", {"value": "x.value"}),
            ],
            op_effects=core.OP_EFFECTS,
        )
        self.assertEqual(len(bad["effect_violations"]), 1)
        with self.assertRaises(NovaError) as ctx:
            assert_effect_ordering(bad)
        self.assertIn("trace.write", str(ctx.exception))


class ScheduleModuleTests(unittest.TestCase):
    def test_schedule_module_schedules_all_graphs_and_rejects_effect_conflict(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "demo",
            "graphs": [
                {"name": "pure", "nodes": [node("a"), node("b", "core.i32.neg", {"value": "a.value"})]},
                {
                    "name": "ordered",
                    "nodes": [
                        node("x"),
                        node("t1", "core.i32.trace", {"value": "x.value"}),
                        node("t2", "core.i32.trace", {"value": "t1.value"}),
                    ],
                },
            ],
        }
        result = schedule_module(module, op_effects=core.OP_EFFECTS)
        self.assertEqual(result["format"], SCHEDULE_FORMAT)
        self.assertEqual([g["graph"] for g in result["graphs"]], ["pure", "ordered"])
        self.assertEqual(result["graphs"][0]["waves"], [["a"], ["b"]])
        self.assertEqual(result["graphs"][1]["order"], ["x", "t1", "t2"])

        bad = {
            "format": "nova.graph/0.1",
            "module": "bad",
            "graphs": [
                {
                    "name": "bad",
                    "nodes": [
                        node("x"),
                        node("t1", "core.i32.trace", {"value": "x.value"}),
                        node("t2", "core.i32.trace", {"value": "x.value"}),
                    ],
                }
            ],
        }
        with self.assertRaises(NovaError) as ctx:
            schedule_module(bad, op_effects=core.OP_EFFECTS)
        self.assertIn("explicit ordering dependency", str(ctx.exception))

    def test_schedule_module_rejects_bad_shapes(self):
        with self.assertRaises(NovaError):
            schedule_module([])
        with self.assertRaises(NovaError):
            schedule_module({"graphs": "nope"})
        with self.assertRaises(NovaError):
            schedule_module({"graphs": [{"name": "a", "nodes": []}, {"name": "a", "nodes": []}]})

    def test_core_validate_module_order_matches_scheduler_for_same_graph(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "m",
            "graphs": [
                {
                    "name": "main",
                    "nodes": [
                        {"id": "seed", "op": "core.const", "version": 1, "attributes": {"value": 1}, "outputs": {"value": "i32"}},
                        {"id": "trace", "op": "core.i32.trace", "version": 1, "inputs": {"value": "seed.value"}, "outputs": {"value": "i32"}, "capability": "trace"},
                        {"id": "trace2", "op": "core.i32.trace", "version": 1, "inputs": {"value": "trace.value"}, "outputs": {"value": "i32"}, "capability": "trace"},
                    ],
                    "outputs": {"out": "trace2.value"},
                    "capabilities": {"trace": "Trace.Write"},
                }
            ],
        }
        core_order = core.validate_module(module)["main"]
        sched = schedule_graph("main", module["graphs"][0]["nodes"], op_effects=core.OP_EFFECTS)
        self.assertEqual(core_order, sched["order"])
        self.assertEqual(sched["effect_violations"], [])


if __name__ == "__main__":
    unittest.main()
