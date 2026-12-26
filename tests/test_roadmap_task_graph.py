"""Guard the 111-item universal roadmap task graph and its execution scopes."""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("autopilot_task_graph", ROOT / "tools" / "autopilot.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
TASK_FILE = ROOT / "tools" / "autopilot_tasks.json"
DOCUMENT = json.loads(TASK_FILE.read_text("utf-8"))
TASKS = DOCUMENT["tasks"]
ROADMAP_TASKS = [task for task in TASKS if task["id"].startswith("U")]


class RoadmapTaskGraphTests(unittest.TestCase):
    def test_all_111_universal_items_are_represented(self):
        self.assertEqual(len(ROADMAP_TASKS), 111)
        self.assertEqual(
            {int(task["id"].split("-")[0][1:]) for task in ROADMAP_TASKS},
            set(range(19)),
        )

    def test_every_universal_item_has_real_owned_paths(self):
        for task in ROADMAP_TASKS:
            with self.subTest(task=task["id"]):
                self.assertTrue(task["owns"])
                self.assertFalse(
                    any(path.startswith("lane/stage-") for path in task["owns"]),
                    task["owns"],
                )
                self.assertTrue(
                    all(isinstance(path, str) and path.strip() for path in task["owns"])
                )

    def test_code_items_have_explicit_regression_test_ownership(self):
        for task in ROADMAP_TASKS:
            code_owned = any(
                path.startswith(pilot.CODE_PREFIXES) for path in task["owns"]
            )
            if code_owned:
                with self.subTest(task=task["id"]):
                    self.assertTrue(
                        any(path.startswith("tests/") for path in task["owns"]),
                        task["owns"],
                    )

    def test_stage_prerequisites_allow_independent_parallel_tracks(self):
        required = {
            0: [],
            1: [0],
            2: [1],
            3: [1],
            4: [2, 3],
            5: [2, 3],
            6: [4, 5],
            7: [4, 5, 6],
            8: [2, 4, 5, 7],
            9: [5, 6, 7, 8],
            10: [4, 5, 7, 8, 9],
            11: [1, 3, 5, 7],
            12: [1, 3, 4],
            13: [3, 4, 5],
            14: [0, 1, 2, 3, 12],
            15: [2, 4],
            16: [4, 5, 12, 13],
            17: [4, 13],
            18: list(range(18)),
        }
        by_stage = {}
        for task in ROADMAP_TASKS:
            stage = int(task["id"].split("-")[0][1:])
            by_stage.setdefault(stage, set()).add(task["id"])
        by_id = {task["id"]: task for task in ROADMAP_TASKS}
        for stage, prerequisites in required.items():
            required_ids = set().union(*(by_stage[p] for p in prerequisites)) if prerequisites else set()
            for task_id in by_stage[stage]:
                with self.subTest(task=task_id):
                    actual_dependencies = set(by_id[task_id].get("deps", []))
                    self.assertTrue(
                        required_ids.issubset(actual_dependencies),
                        f"missing prerequisites: {sorted(required_ids - actual_dependencies)}",
                    )
        # Stages 2 and 3 are intentionally independent after Stage 1.
        self.assertFalse(
            any(dep.startswith("U3-") for task in ROADMAP_TASKS if task["id"].startswith("U2-")
                 for dep in task.get("deps", []))
        )
        self.assertFalse(
            any(dep.startswith("U2-") for task in ROADMAP_TASKS if task["id"].startswith("U3-")
                 for dep in task.get("deps", []))
        )

    def test_task_registry_is_well_formed_and_acyclic(self):
        self.assertIs(pilot.validate_task_graph(TASKS), TASKS)

    def test_selecting_a_late_stage_item_includes_transitive_prerequisites(self):
        selected = pilot.select_task_dependencies(TASKS, ["U10-6"])
        selected_ids = {task["id"] for task in selected}
        by_id = {task["id"]: task for task in TASKS}
        pending = ["U10-6"]
        expected = set()
        while pending:
            task_id = pending.pop()
            if task_id in expected:
                continue
            expected.add(task_id)
            pending.extend(by_id[task_id].get("deps", []))
        self.assertEqual(selected_ids, expected)
        self.assertIn("U1-1", selected_ids)
        self.assertNotIn("U11-1", selected_ids)

    def test_selecting_docs_includes_the_entire_roadmap(self):
        selected = pilot.select_task_dependencies(TASKS, ["DOCS"])
        self.assertEqual({task["id"] for task in selected},
                         {task["id"] for task in TASKS})

    def test_unknown_selected_task_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown task ids"):
            pilot.select_task_dependencies(TASKS, ["U99-1"])

    def test_validator_rejects_missing_dependencies_and_cycles(self):
        base = [
            {"id": "A", "title": "A", "details": "A", "owns": ["docs/a.md"], "deps": ["B"]},
            {"id": "B", "title": "B", "details": "B", "owns": ["docs/b.md"], "deps": ["A"]},
        ]
        with self.assertRaisesRegex(ValueError, "dependency cycle"):
            pilot.validate_task_graph(base)
        base[1]["deps"] = ["MISSING"]
        with self.assertRaisesRegex(ValueError, "missing dependencies"):
            pilot.validate_task_graph(base)

    def test_validator_rejects_placeholder_roadmap_scopes(self):
        bad = [
            {"id": "U0-1", "title": "A", "details": "A",
             "owns": ["lane/stage-0"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "placeholder lane scope"):
            pilot.validate_task_graph(bad)

    def test_validator_requires_tests_for_code_tasks(self):
        bad = [
            {"id": "U0-1", "title": "A", "details": "A",
             "owns": ["src/nova/new_module.py"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "regression-test path"):
            pilot.validate_task_graph(bad)


if __name__ == "__main__":
    unittest.main()
