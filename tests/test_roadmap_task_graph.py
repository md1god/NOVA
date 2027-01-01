"""Guard the 114-item universal roadmap task graph and its execution scopes."""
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
    def test_all_114_universal_items_are_represented(self):
        self.assertEqual(len(ROADMAP_TASKS), 114)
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

    def test_no_whole_stage_gate_dependencies(self):
        # SPRINT v3: stage gating removed. Tasks may keep only real code/format/spec deps.
        # This test forbids reintroducing whole-stage gate deps.
        by_stage = {}
        for task in ROADMAP_TASKS:
            stage = int(task["id"].split("-")[0][1:])
            by_stage.setdefault(stage, []).append(task["id"])
        by_id = {task["id"]: task for task in ROADMAP_TASKS}
        for task_id, task in by_id.items():
            deps = set(task.get("deps", []))
            for stage, members in by_stage.items():
                if len(members) <= 1:
                    continue
                # no task should depend on ALL members of another multi-member stage
                if task_id in members:
                    continue
                if all(m in deps for m in members):
                    self.fail(
                        f"{task_id} has whole-stage gate dep on U{stage} ({len(members)} members)"
                    )
        # Stages 2 and 3 remain independent.
        self.assertFalse(
            any(dep.startswith("U3-") for task in ROADMAP_TASKS if task["id"].startswith("U2-")
                 for dep in task.get("deps", []))
        )
        self.assertFalse(
            any(dep.startswith("U2-") for task in ROADMAP_TASKS if task["id"].startswith("U3-")
                 for dep in task.get("deps", []))
        )

    def test_dependent_work_within_a_stage_is_sequenced(self):
        required = {
            "U0-2": [], "U0-3": ["U0-1", "U0-2"],
            "U0-4": ["U0-1"], "U0-5": ["U0-1", "U0-3"],
            "U1-3": ["U1-1", "U1-2"], "U1-4": ["U1-1", "U1-2", "U1-3"],
            "U1-5": ["U1-1", "U1-2", "U1-3", "U1-4"],
            "U2-2": ["U2-1"], "U2-3": ["U2-1"], "U2-4": ["U2-1"],
            "U2-5": ["U2-1"],
            "U2-6": [],
            "U3-2": ["U3-1"], "U3-3": ["U3-2"],
            "U3-4": ["U3-2", "U3-3"], "U3-5": ["U3-2", "U3-3", "U3-4"],
            "U3-6": ["U3-4", "U3-5"],
            "U4-2": ["U4-1"], "U4-3": ["U4-2"], "U4-4": ["U4-3"],
            "U4-5": ["U4-3", "U4-4"], "U4-6": ["U4-5"],
            "U5-3": ["U5-1"], "U5-4": ["U5-3"], "U5-5": ["U5-3", "U5-4"],
            "U6-2": ["U6-1"], "U6-3": ["U6-1"], "U6-4": ["U6-1"],
            "U6-5": ["U6-2", "U6-3", "U6-4"],
            "U7-2": ["U7-1"], "U7-3": ["U7-1", "U7-2"],
            "U7-4": ["U7-1", "U7-2"], "U7-5": ["U7-3", "U7-4"],
            "U7-6": ["U7-5"],
            "U8-2": ["U8-1"], "U8-3": ["U8-1", "U8-2"],
            "U8-4": ["U8-1", "U8-2"], "U8-5": ["U8-2", "U8-3", "U8-4"],
            "U9-2": ["U9-1"], "U9-3": ["U9-1"],
            "U9-4": ["U9-2", "U9-3"], "U9-5": ["U9-1", "U9-2", "U9-3", "U9-4"],
            "U10-2": ["U10-1"], "U10-3": ["U10-1"], "U10-4": ["U10-1"],
            "U10-5": ["U10-1"],
            "U10-6": ["U10-2", "U10-3", "U10-4", "U10-5"],
            "U11-2": ["U11-1"], "U11-3": ["U11-1", "U11-2"],
            "U11-4": ["U11-1"], "U11-5": ["U11-2"],
            "U11-6": ["U11-4", "U11-5"],
            "U11-7": ["U11-1", "U11-3", "U11-6"],
            "U12-2": ["U12-1"], "U12-3": ["U12-2"], "U12-4": ["U12-2"],
            "U12-5": ["U12-1"], "U12-6": ["U12-2", "U12-3", "U12-4", "U12-5"],
            "U12-7": ["U12-6"],
            "U13-2": ["U13-1"], "U13-6": ["U13-1", "U13-2"],
            "U13-3": ["U13-2", "U13-6"], "U13-4": ["U13-2", "U13-6"],
            "U13-5": ["U13-2", "U13-6"],
            "U14-2": ["U14-1"], "U14-3": ["U14-1"],
            "U14-4": ["U14-1", "U14-2"], "U14-5": ["U14-4"],
            "U14-6": ["U14-2", "U14-5"],
            "U14-7": ["U14-2", "U14-3", "U14-4", "U14-5", "U14-6"],
            "U15-3": ["U15-1", "U15-2"], "U15-4": ["U15-3"],
            "U15-5": ["U15-4"], "U15-6": ["U15-5"],
            "U16-2": ["U16-1"], "U16-3": ["U16-2"],
            "U16-4": ["U16-2", "U16-3"], "U16-5": ["U16-4"],
            "U16-6": ["U16-5"],
            "U17-2": ["U17-1"], "U17-3": ["U17-2"],
            "U17-4": ["U17-3"], "U17-5": ["U17-4"], "U17-6": ["U17-4"],
            "U18-2": ["U18-1"], "U18-3": ["U18-1"], "U18-4": ["U18-1"],
            "U18-5": ["U18-2", "U18-3"], "U18-6": ["U18-4", "U18-5"],
        }
        by_id = {task["id"]: task for task in ROADMAP_TASKS}
        for task_id, dependencies in required.items():
            with self.subTest(task=task_id):
                self.assertTrue(
                    set(dependencies).issubset(set(by_id[task_id].get("deps", []))),
                    f"missing intra-stage dependencies for {task_id}",
                )

    def test_change_records_end_with_exact_status_line(self):
        records = sorted((ROOT / "docs/changes").glob("*.md"))
        self.assertTrue(records)
        allowed = {"STATUS: complete", "STATUS: partial"}
        for path in records:
            with self.subTest(record=path.name):
                raw = path.read_bytes()
                self.assertNotIn(b"\r", raw, f"{path.name} must use LF line endings")
                text = raw.decode("utf-8")
                lines = text.split("\n")
                self.assertTrue(text.endswith("\n"), f"{path.name} must end with a newline")
                self.assertIn(
                    lines[-2], allowed,
                    f"{path.name} last line must be exactly 'STATUS: complete' or 'STATUS: partial'",
                )

    def test_task_registry_is_well_formed_and_acyclic(self):
        self.assertIs(pilot.validate_task_graph(TASKS), TASKS)

    def test_final_docs_task_runs_after_all_work_is_terminal(self):
        tasks = [
            {"id": "A", "title": "A", "details": "A", "owns": ["src/a.py", "tests/a.py"]},
            {"id": "B", "title": "B", "details": "B", "owns": ["src/b.py", "tests/b.py"], "deps": ["A"]},
            {"id": "DOCS", "title": "Docs", "details": "Docs", "owns": ["README.md", "FINDINGS.md"], "last": True},
        ]
        self.assertEqual(pilot.ready_tasks(tasks, {"A": {"status": "blocked"}}, {}), [])
        ready = pilot.ready_tasks(
            tasks,
            {"A": {"status": "blocked"}, "B": {"status": "done"}},
            {},
        )
        self.assertEqual([task["id"] for task in ready], ["DOCS"])

    def test_review_quorum_requires_one_author_plus_independent_reviewers(self):
        self.assertEqual(pilot.minimum_usable_models(1), 2)
        self.assertEqual(pilot.minimum_usable_models(2), 3)
        with self.assertRaisesRegex(ValueError, "at least one"):
            pilot.minimum_usable_models(0)
        with self.assertRaisesRegex(ValueError, "at least one"):
            pilot.minimum_usable_models(True)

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
        # transitive closure must be exact
        self.assertEqual(selected_ids, expected)
        # selected item itself is present
        self.assertIn("U10-6", selected_ids)
        # unrelated stage item is not pulled in
        self.assertNotIn("U11-1", selected_ids)
        # direct deps of U10-6 (real, non-gate) are included
        for dep in by_id["U10-6"].get("deps", []):
            self.assertIn(dep, selected_ids)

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
            {"id": "B", "title": "B", "details": "B", "owns": ["docs/b.md"], "deps": ["A"], "last": True},
        ]
        with self.assertRaisesRegex(ValueError, "dependency cycle"):
            pilot.validate_task_graph(base)
        base[1]["deps"] = ["MISSING"]
        with self.assertRaisesRegex(ValueError, "missing dependencies"):
            pilot.validate_task_graph(base)

    def test_registry_requires_exactly_one_final_task(self):
        base = [
            {"id": "A", "title": "A", "details": "A", "owns": ["docs/a.md"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "exactly one final task"):
            pilot.validate_task_graph(base)

    def test_registry_rejects_unsafe_reference_paths_and_unknown_fields(self):
        base = [
            {"id": "A", "title": "A", "details": "A", "owns": ["docs/a.md"],
             "refs": ["../secret.txt"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "unsafe reference path"):
            pilot.validate_task_graph(base)
        base[0]["refs"] = [".git/config"]
        with self.assertRaisesRegex(ValueError, "unsafe reference path"):
            pilot.validate_task_graph(base)
        base[0]["refs"] = ["Explorer/research/data.js"]
        base[0]["unexpected"] = True
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            pilot.validate_task_graph(base)

    def test_registry_allows_only_one_boolean_final_task(self):
        base = [
            {"id": "A", "title": "A", "details": "A", "owns": ["docs/a.md"],
             "last": "yes", "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "invalid last flag"):
            pilot.validate_task_graph(base)
        base[0]["last"] = True
        base.append(
            {"id": "B", "title": "B", "details": "B", "owns": ["docs/b.md"],
             "last": True, "deps": []}
        )
        with self.assertRaisesRegex(ValueError, "exactly one final task"):
            pilot.validate_task_graph(base)

    def test_validator_rejects_placeholder_roadmap_scopes(self):
        bad = [
            {"id": "U0-1", "title": "A", "details": "A",
             "owns": ["lane/stage-0"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "placeholder lane scope"):
            pilot.validate_task_graph(bad)

    def test_validator_rejects_traversal_in_owned_paths(self):
        bad = [
            {"id": "U0-1", "title": "A", "details": "A",
             "owns": ["docs/../secrets.txt"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "unsafe owned path"):
            pilot.validate_task_graph(bad)

    def test_prompt_uses_the_matching_roadmap(self):
        universal = pilot.Autopilot.prompt(
            None,
            {"id": "U0-1", "title": "audit", "details": "review", "owns": ["docs/audit.md"]},
            "",
        )
        legacy = pilot.Autopilot.prompt(
            None,
            {"id": "S4-3", "title": "replay", "details": "replay", "owns": ["src/nova/archive.py"]},
            "",
        )
        self.assertIn("docs/ROADMAP-UNIVERSAL.md", universal)
        self.assertIn("docs/roadmap.md", legacy)

    def test_validator_requires_tests_for_code_tasks(self):
        bad = [
            {"id": "U0-1", "title": "A", "details": "A",
             "owns": ["src/nova/new_module.py"], "deps": []},
        ]
        with self.assertRaisesRegex(ValueError, "regression-test path"):
            pilot.validate_task_graph(bad)


if __name__ == "__main__":
    unittest.main()
