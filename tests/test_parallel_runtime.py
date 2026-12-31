import threading
import time
import unittest

from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.parallel import (
    PARALLEL_FORMAT,
    assert_race_free,
    detect_data_races,
    execute_graph_parallel,
    execute_parallel,
)
from nova.scheduler import schedule_graph


def node(node_id, op="core.const", inputs=None, outputs=None):
    return {"id": node_id, "op": op, "inputs": inputs or {}, "outputs": outputs or {"value": "i32"}}


class RaceDetectionTests(unittest.TestCase):
    def test_detects_scheduler_effect_violation(self):
        plan = schedule_graph(
            "g",
            [
                node("x"),
                node("t1", "core.i32.trace", {"value": "x.value"}),
                node("t2", "core.i32.trace", {"value": "x.value"}),
            ],
            op_effects={"core.i32.trace": {"effects": ("trace.write",), "requires": "Trace.Write"}},
        )
        races = detect_data_races(plan)
        self.assertTrue(any(r["kind"] == "effect_order" for r in races))
        with self.assertRaises(NovaError) as ctx:
            assert_race_free(plan)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_detects_duplicate_node_and_duplicate_wave_membership(self):
        plan = {"graph": "g", "order": ["a"], "waves": [["a"], ["a"]], "nodes": [node("a"), node("a")]}
        races = detect_data_races(plan)
        kinds = {r["kind"] for r in races}
        self.assertIn("duplicate_node", kinds)
        self.assertIn("duplicate_schedule", kinds)

    def test_clean_plan_is_race_free(self):
        plan = schedule_graph("g", [node("a"), node("b", "core.i32.neg", {"value": "a.value"})])
        plan = {**plan, "nodes": [node("a"), node("b", "core.i32.neg", {"value": "a.value"})]}
        self.assertEqual(detect_data_races(plan), [])
        self.assertEqual(assert_race_free(plan), [])


class ParallelExecutionTests(unittest.TestCase):
    def test_independent_wave_runs_in_parallel_and_collects_deterministically(self):
        plan = schedule_graph(
            "g",
            [
                node("a"),
                node("b"),
                node("c", "core.i32.add.checked", {"left": "a.value", "right": "b.value"}),
            ],
        )
        plan = {**plan, "nodes": [node("a"), node("b"), node("c", "core.i32.add.checked", {"left": "a.value", "right": "b.value"})]}

        barrier = threading.Barrier(2, timeout=2)
        seen_threads = {}

        def run_node(node_id, _node, results):
            if node_id in {"a", "b"}:
                seen_threads[node_id] = threading.current_thread().name
                barrier.wait(timeout=2)
                return {"a": 1, "b": 2}[node_id]
            return results["a"] + results["b"]

        result = execute_parallel(plan, run_node, max_workers=2)
        self.assertEqual(result["format"], PARALLEL_FORMAT)
        self.assertEqual(result["results"], {"a": 1, "b": 2, "c": 3})
        self.assertEqual(result["waves"], [["a", "b"], ["c"]])
        self.assertTrue(result["wave_reports"][0]["parallel"])
        self.assertFalse(result["wave_reports"][1]["parallel"])
        self.assertEqual(len(set(seen_threads.values())), 2)

    def test_execute_graph_parallel_schedules_then_runs(self):
        nodes = [
            node("seed"),
            node("left", "core.i32.neg", {"value": "seed.value"}),
            node("right", "core.i32.neg", {"value": "seed.value"}),
            node("join", "core.i32.add.checked", {"left": "left.value", "right": "right.value"}),
        ]
        barrier = threading.Barrier(2, timeout=2)

        def run_node(node_id, _node, results):
            if node_id == "seed":
                return 10
            if node_id in {"left", "right"}:
                barrier.wait(timeout=2)
                return -results["seed"]
            return results["left"] + results["right"]

        result = execute_graph_parallel("g", nodes, run_node, max_workers=2)
        self.assertEqual(result["results"]["join"], -20)
        self.assertEqual(result["order"], ["seed", "left", "right", "join"])

    def test_wave_error_selection_is_deterministic(self):
        plan = schedule_graph("g", [node("a"), node("b")])
        plan = {**plan, "nodes": [node("a"), node("b")]}
        lock = threading.Lock()
        seen = []

        def run_node(node_id, _node, _results):
            with lock:
                seen.append(node_id)
            time.sleep(0.01 if node_id == "b" else 0.05)
            raise ValueError(f"boom-{node_id}")

        with self.assertRaises(NovaError) as ctx:
            execute_parallel(plan, run_node, max_workers=2)
        # deterministic by wave order ["a","b"]
        self.assertIn("boom-a", str(ctx.exception))
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)
        self.assertEqual(sorted(seen), ["a", "b"])

    def test_runtime_duplicate_result_detected(self):
        # plan with duplicate node id in waves bypasses pre-dedup only if constructed badly;
        # here we simulate a pre-populated slot by using a plan that schedules same node twice.
        plan = {"graph": "g", "order": ["a"], "waves": [["a"], ["a"]], "nodes": [node("a")], "effect_violations": []}
        with self.assertRaises(NovaError) as ctx:
            execute_parallel(plan, lambda *_: 1)
        self.assertIn("multiple waves", str(ctx.exception).lower())

    def test_invalid_inputs_fail_closed(self):
        good_plan = {**schedule_graph("g", [node("a")]), "nodes": [node("a")]}
        with self.assertRaises(NovaError):
            execute_parallel(good_plan, run_node=None)  # type: ignore[arg-type]
        with self.assertRaises(NovaError):
            execute_parallel(good_plan, lambda *_: 1, max_workers=0)
        bad = {**good_plan, "waves": [["a"], ["a"]]}
        with self.assertRaises(NovaError):
            execute_parallel(bad, lambda *_: 1)

    def test_effect_violation_blocks_parallel_execution(self):
        plan = schedule_graph(
            "g",
            [node("x"), node("t1", "core.i32.trace", {"value": "x.value"}), node("t2", "core.i32.trace", {"value": "x.value"})],
            op_effects={"core.i32.trace": {"effects": ("trace.write",)}},
        )
        plan = {**plan, "nodes": [node("x"), node("t1", "core.i32.trace", {"value": "x.value"}), node("t2", "core.i32.trace", {"value": "x.value"})]}
        with self.assertRaises(NovaError) as ctx:
            execute_parallel(plan, lambda *_: 1)
        self.assertIn("Data race/conflict", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
