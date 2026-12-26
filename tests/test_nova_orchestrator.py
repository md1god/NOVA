import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "nova_orchestrator.py"


def load_module():
    spec = importlib.util.spec_from_file_location("nova_orchestrator", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class NovaOrchestratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()

    def sample_registry(self):
        return {
            "schema": "nova-orchestrator-task-registry/1",
            "updated_at": "2026-12-25",
            "tasks": [
                {
                    "id": "A",
                    "title": "Done base",
                    "status": "done",
                    "owner": "alice",
                    "depends_on": [],
                    "paths": ["src/a.py"],
                    "blocked_reason": "",
                    "evidence": ["commit aaa"],
                },
                {
                    "id": "B",
                    "title": "Ready after A",
                    "status": "ready",
                    "owner": "bob",
                    "depends_on": ["A"],
                    "paths": ["src/b.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "C",
                    "title": "Blocked external",
                    "status": "blocked",
                    "owner": "carol",
                    "depends_on": ["A"],
                    "paths": ["src/c.py"],
                    "blocked_reason": "external approval required",
                    "evidence": [],
                },
                {
                    "id": "D",
                    "title": "Waiting on B",
                    "status": "ready",
                    "owner": "dave",
                    "depends_on": ["B"],
                    "paths": ["docs/d.md"],
                    "blocked_reason": "",
                    "evidence": [],
                },
            ],
        }

    def test_status_counts(self):
        result = self.mod.compute_status(self.sample_registry())
        self.assertEqual(result["command"], "status")
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["counts"]["done"], 1)
        self.assertEqual(result["counts"]["ready"], 2)
        self.assertEqual(result["counts"]["blocked"], 1)
        self.assertEqual(result["counts"]["partial"], 0)
        self.assertEqual(result["counts"]["in_progress"], 0)

    def test_next_returns_only_ready_with_deps_satisfied(self):
        result = self.mod.compute_next(self.sample_registry(), max_agents=10)
        self.assertEqual(result["command"], "next")
        self.assertEqual([t["id"] for t in result["ready"]], ["B"])
        self.assertEqual([t["id"] for t in result["selected"]], ["B"])
        # D depends on B which is not done, so it is not ready.
        blocked = {item["id"]: item for item in result["blocked_by_deps"]}
        self.assertIn("D", blocked)
        self.assertEqual(blocked["D"]["unmet_deps"], ["B"])

    def test_next_respects_max_agents(self):
        reg = self.sample_registry()
        reg["tasks"].append(
            {
                "id": "E",
                "title": "Also ready",
                "status": "ready",
                "owner": "erin",
                "depends_on": ["A"],
                "paths": ["src/e.py"],
                "blocked_reason": "",
                "evidence": [],
            }
        )
        result = self.mod.compute_next(reg, max_agents=1)
        self.assertEqual(result["ready_count"], 2)
        self.assertEqual(result["selected_count"], 1)
        self.assertEqual([t["id"] for t in result["ready"]], ["B", "E"])  # deterministic lexical order
        self.assertEqual([t["id"] for t in result["selected"]], ["B"])

    def test_next_respects_paths_reserved_by_in_progress_tasks(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "A",
                    "title": "Already in progress",
                    "status": "in_progress",
                    "owner": "one",
                    "depends_on": [],
                    "paths": ["src/shared"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "B",
                    "title": "Conflicts with active owner",
                    "status": "ready",
                    "owner": "two",
                    "depends_on": [],
                    "paths": ["src/shared/module.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "C",
                    "title": "Independent work",
                    "status": "ready",
                    "owner": "three",
                    "depends_on": [],
                    "paths": ["src/other.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
            ],
        }
        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual([task["id"] for task in result["selected"]], ["C"])
        self.assertEqual(result["blocked_by_resources"][0]["id"], "B")
        self.assertEqual(result["blocked_by_resources"][0]["conflicts_with"][0]["task_id"], "A")

    def test_next_does_not_select_overlapping_owned_paths(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "A",
                    "title": "Owns docs tree",
                    "status": "ready",
                    "owner": "one",
                    "depends_on": [],
                    "paths": ["docs/orchestration"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "B",
                    "title": "Owns nested registry file",
                    "status": "ready",
                    "owner": "two",
                    "depends_on": [],
                    "paths": ["docs/orchestration/task-registry.json"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "C",
                    "title": "Independent task",
                    "status": "ready",
                    "owner": "three",
                    "depends_on": [],
                    "paths": ["src/independent.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
            ],
        }
        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual([task["id"] for task in result["selected"]], ["A", "C"])
        self.assertEqual(result["blocked_by_resources"][0]["id"], "B")
        self.assertEqual(result["blocked_by_resources"][0]["conflicts_with"][0]["task_id"], "A")

    def test_validate_detects_missing_dep_duplicate_id_invalid_status(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "X",
                    "title": "One",
                    "status": "weird",
                    "owner": "o",
                    "depends_on": ["MISSING"],
                    "paths": ["src/x.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "X",
                    "title": "Duplicate",
                    "status": "ready",
                    "owner": "o",
                    "depends_on": [],
                    "paths": ["src/y.py"],
                    "blocked_reason": "",
                    "evidence": [],
                },
            ],
        }
        errors = self.mod.validate_registry(reg)
        codes = {e["code"] for e in errors}
        self.assertIn("invalid_status", codes)
        self.assertIn("missing_dep", codes)
        self.assertIn("duplicate_id", codes)

    def test_task_count_limit_prevents_error_list_amplification(self):
        data = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": ["not-a-task"] * 5,
        }
        with patch.object(self.mod, "MAX_TASKS", 3):
            tasks, errors = self.mod._tasks(data)
        self.assertEqual(tasks, [])
        self.assertEqual([error["code"] for error in errors], ["registry_limit"])

    def test_validate_rejects_task_count_above_resource_limit(self):
        reg = self.sample_registry()
        with patch.object(self.mod, "MAX_TASKS", 3):
            errors = self.mod.validate_registry(reg)
            self.assertEqual(
                [error["code"] for error in errors],
                ["registry_limit"],
            )
            self.assertIn("task count 4 exceeds the limit of 3", errors[0]["message"])
            result = self.mod.compute_next(reg, max_agents=10)
        self.assertEqual(result["selected"], [])
        self.assertIn("registry_limit", {error["code"] for error in result["structural_errors"]})

    def test_validate_rejects_total_owned_paths_above_resource_limit(self):
        reg = self.sample_registry()
        with patch.object(self.mod, "MAX_TOTAL_PATHS", 3):
            errors = self.mod.validate_registry(reg)
            self.assertEqual(
                [error["code"] for error in errors],
                ["registry_limit"],
            )
            self.assertIn("owned path count 4 exceeds the limit of 3", errors[0]["message"])
            result = self.mod.compute_next(reg, max_agents=10)
        self.assertEqual(result["selected"], [])
        self.assertIn("registry_limit", {error["code"] for error in result["structural_errors"]})

    def test_validate_rejects_total_dependencies_above_resource_limit(self):
        reg = self.sample_registry()
        with patch.object(self.mod, "MAX_TOTAL_DEPENDENCIES", 1):
            errors = self.mod.validate_registry(reg)
            self.assertEqual(
                [error["code"] for error in errors],
                ["registry_limit"],
            )
            self.assertIn("dependency count 3 exceeds the limit of 1", errors[0]["message"])
            result = self.mod.compute_next(reg, max_agents=10)
        self.assertEqual(result["selected"], [])
        self.assertIn("registry_limit", {error["code"] for error in result["structural_errors"]})

    def test_ownership_conflict_reports_are_bounded(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": f"T{i}", "title": f"Task {i}", "status": "ready", "owner": "agent",
                    "depends_on": [], "paths": ["src/shared.py"],
                    "blocked_reason": "", "evidence": [],
                }
                for i in range(6)
            ],
        }
        with patch.object(self.mod, "MAX_OWNERSHIP_CONFLICTS", 2):
            errors = self.mod.validate_registry(reg)
            result = self.mod.compute_next(reg, max_agents=10)
        self.assertEqual(
            sum(error["code"] == "ownership_conflict" for error in errors),
            2,
        )
        self.assertIn("registry_limit", {error["code"] for error in errors})
        self.assertEqual(result["selected"], [])
        self.assertIn(
            "registry_limit",
            {error["code"] for error in result["structural_errors"]},
        )

    def test_validate_normalizes_each_distinct_owned_path_only_once(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "A", "title": "First", "status": "ready", "owner": "one",
                    "depends_on": [], "paths": ["src/shared.py"],
                    "blocked_reason": "", "evidence": [],
                },
                {
                    "id": "B", "title": "Second", "status": "ready", "owner": "two",
                    "depends_on": [], "paths": ["src/shared.py"],
                    "blocked_reason": "", "evidence": [],
                },
            ],
        }
        normalize = self.mod._normalize_path
        with patch.object(self.mod, "_normalize_path", wraps=normalize) as mocked:
            errors = self.mod.validate_registry(reg)
        self.assertEqual(mocked.call_count, 1)
        conflicts = [error for error in errors if error["code"] == "ownership_conflict"]
        self.assertEqual(len(conflicts), 1)

    def test_validate_detects_ownership_conflicts_among_active_tasks(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "T1",
                    "title": "Touches docs area",
                    "status": "ready",
                    "owner": "o1",
                    "depends_on": [],
                    "paths": ["docs/orchestration"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "T2",
                    "title": "Touches overlapping docs file",
                    "status": "in_progress",
                    "owner": "o2",
                    "depends_on": [],
                    "paths": ["docs/orchestration/task-registry.json"],
                    "blocked_reason": "",
                    "evidence": [],
                },
                {
                    "id": "T3",
                    "title": "Done task can overlap",
                    "status": "done",
                    "owner": "o3",
                    "depends_on": [],
                    "paths": ["docs/orchestration"],
                    "blocked_reason": "",
                    "evidence": [],
                },
            ],
        }
        errors = self.mod.validate_registry(reg)
        conflicts = [e for e in errors if e["code"] == "ownership_conflict"]
        self.assertEqual(len(conflicts), 1)
        self.assertIn("T1", conflicts[0]["message"])
        self.assertIn("T2", conflicts[0]["message"])
        self.assertNotIn("T3", conflicts[0]["message"])

    def test_path_overlap_normalizes_dot_and_parent_segments(self):
        self.assertTrue(self.mod._paths_overlap(
            "src/nova/../nova/core.py", "src/nova/core.py"
        ))
        self.assertTrue(self.mod._paths_overlap(
            "src/./nova/core.py", "src/nova/core.py"
        ))
        self.assertTrue(self.mod._paths_overlap(".", "src/nova/core.py"))

    def test_symlink_aliases_resolve_to_the_same_owned_file(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            target = root / "src" / "nova"
            target.mkdir(parents=True)
            (target / "core.py").write_text("pass\\n", encoding="utf-8")
            (root / "src" / "core.py").write_text("pass\\n", encoding="utf-8")
            alias = root / "alias"
            try:
                alias.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are not available on this runner")
            self.assertTrue(self.mod._paths_overlap(
                "alias/core.py", "src/nova/core.py", root=root
            ))
            # Preserve filesystem semantics when a parent component follows a symlink.
            self.assertEqual(
                self.mod._normalize_path("alias/../core.py", root=root),
                "src/core.py",
            )

            outside = Path(tmp) / "outside"
            outside.mkdir()
            external = root / "external"
            try:
                external.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are not available on this runner")
            self.assertFalse(self.mod._path_is_safe("external/secret.py", root=root))

    def test_next_never_selects_aliases_of_the_same_file_in_parallel(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "A", "title": "Alias path", "status": "ready", "owner": "one",
                    "depends_on": [], "paths": ["src/nova/../nova/core.py"],
                    "blocked_reason": "", "evidence": [],
                },
                {
                    "id": "B", "title": "Canonical path", "status": "ready", "owner": "two",
                    "depends_on": [], "paths": ["src/nova/core.py"],
                    "blocked_reason": "", "evidence": [],
                },
                {
                    "id": "C", "title": "Independent", "status": "ready", "owner": "three",
                    "depends_on": [], "paths": ["src/nova/other.py"],
                    "blocked_reason": "", "evidence": [],
                },
            ],
        }
        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual([task["id"] for task in result["selected"]], ["A", "C"])
        self.assertEqual(result["blocked_by_resources"][0]["id"], "B")

    def test_unsafe_paths_are_reported_and_not_scheduled(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "A", "title": "Escapes repository", "status": "ready", "owner": "one",
                    "depends_on": [], "paths": ["../../outside.py"],
                    "blocked_reason": "", "evidence": [],
                },
                {
                    "id": "B", "title": "Absolute path", "status": "ready", "owner": "two",
                    "depends_on": [], "paths": ["/tmp/outside.py"],
                    "blocked_reason": "", "evidence": [],
                },
            ],
        }
        result = self.mod.compute_next(reg, max_agents=2)
        self.assertEqual(result["selected"], [])
        # Invalid paths are registry-level validation failures, so scheduling
        # stops before per-task path classification and reports structural errors.
        self.assertEqual(result["blocked_by_paths"], [])
        invalid = {item["task_id"] for item in result["structural_errors"]
                   if item["code"] == "invalid_path"}
        self.assertEqual(invalid, {"A", "B"})
        codes = {item["code"] for item in self.mod.validate_registry(reg)}
        self.assertIn("invalid_path", codes)

    def test_validate_requires_reason_for_blocked(self):
        reg = {
            "schema": "nova-orchestrator-task-registry/1",
            "tasks": [
                {
                    "id": "B1",
                    "title": "Blocked no reason",
                    "status": "blocked",
                    "owner": "o",
                    "depends_on": [],
                    "paths": ["src/x.py"],
                    "blocked_reason": " ",
                    "evidence": [],
                }
            ],
        }
        errors = self.mod.validate_registry(reg)
        codes = {e["code"] for e in errors}
        self.assertIn("blocked_missing_reason", codes)

    def test_load_registry_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text(
                '{"schema":"nova-orchestrator-task-registry/1",'
                '"schema":"nova-orchestrator-task-registry/2","tasks":[]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(SystemExit, "duplicate JSON object key 'schema'"):
                self.mod.load_registry(path)

    def test_load_registry_rejects_oversized_files_before_json_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oversized.json"
            path.write_bytes(b" " * 17)
            with patch.object(self.mod, "MAX_REGISTRY_BYTES", 16):
                with self.assertRaisesRegex(SystemExit, "registry exceeds 16 bytes"):
                    self.mod.load_registry(path)

    def test_json_preflight_ignores_escaped_string_contents_and_whitespace(self):
        value = 'quoted "text", separators: , : ] } [ { backslash ' + chr(92) + '\nline and tab\t'
        payload = json.dumps({"note": value}, indent=2)
        with patch.object(self.mod, "MAX_REGISTRY_TOKENS", 3):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "escaped.json"
                path.write_text(payload, encoding="utf-8")
                self.assertEqual(self.mod.load_registry(path), {"note": value})

    def test_load_registry_rejects_excessive_json_tokens_before_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token-heavy.json"
            path.write_text('{"tasks":[{"a":1,"b":2}]}', encoding="utf-8")
            with patch.object(self.mod, "MAX_REGISTRY_TOKENS", 3):
                with patch.object(self.mod.json, "loads",
                                  side_effect=AssertionError("json.loads must not run")):
                    with self.assertRaisesRegex(SystemExit, "JSON token limit"):
                        self.mod.load_registry(path)

    def test_cli_validate_real_registry(self):
        proc = run_cli("--registry", "docs/orchestration/task-registry.json", "validate")
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["error_count"], 0)

    def test_cli_status_and_next_json(self):
        status_proc = run_cli("--registry", "docs/orchestration/task-registry.json", "status")
        self.assertEqual(status_proc.returncode, 0, msg=status_proc.stdout + status_proc.stderr)
        status = json.loads(status_proc.stdout)
        self.assertEqual(status["command"], "status")
        self.assertIn("counts", status)
        self.assertGreater(status["total"], 0)

        next_proc = run_cli(
            "--registry",
            "docs/orchestration/task-registry.json",
            "next",
            "--max-agents",
            "2",
        )
        self.assertEqual(next_proc.returncode, 0, msg=next_proc.stdout + next_proc.stderr)
        nxt = json.loads(next_proc.stdout)
        self.assertEqual(nxt["command"], "next")
        self.assertEqual(nxt["max_agents"], 2)
        self.assertLessEqual(nxt["selected_count"], 2)
        self.assertEqual(nxt["selected_count"], len(nxt["selected"]))

    def test_cli_next_rejects_negative_max_agents(self):
        proc = run_cli("--registry", "docs/orchestration/task-registry.json", "next", "--max-agents", "-1")
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stdout)
        self.assertFalse(payload["ok"])


    def test_next_rejects_missing_or_unknown_registry_schema(self):
        for schema in (None, "nova-orchestrator-task-registry/2"):
            reg = self.sample_registry()
            if schema is None:
                reg.pop("schema")
            else:
                reg["schema"] = schema
            with self.subTest(schema=schema):
                errors = self.mod.validate_registry(reg)
                self.assertIn("invalid_schema", {error["code"] for error in errors})
                result = self.mod.compute_next(reg, max_agents=3)
                self.assertEqual(result["selected"], [])
                self.assertIn(
                    "invalid_schema",
                    {error["code"] for error in result["structural_errors"]},
                )

    def test_next_fails_closed_when_any_task_has_an_unknown_status(self):
        reg = self.sample_registry()
        reg["tasks"][1]["status"] = "unexpected"

        result = self.mod.compute_next(reg, max_agents=3)

        self.assertEqual(result["selected"], [])
        self.assertEqual(result["ready"], [])
        self.assertIn("invalid_status", {error["code"] for error in result["structural_errors"]})

    def test_required_list_fields_reject_null_and_prevent_scheduling(self):
        reg = self.sample_registry()
        reg["tasks"][1]["paths"] = None

        errors = self.mod.validate_registry(reg)
        self.assertIn("bad_field_type", {error["code"] for error in errors})

        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual(result["selected"], [])
        self.assertEqual(result["ready"], [])
        self.assertIn("bad_field_type", {error["code"] for error in result["structural_errors"]})

    def test_next_fails_closed_on_missing_dependencies(self):
        reg = self.sample_registry()
        reg["tasks"][1]["depends_on"] = ["DOES_NOT_EXIST"]

        result = self.mod.compute_next(reg, max_agents=3)

        self.assertEqual(result["selected"], [])
        self.assertEqual(result["ready"], [])
        self.assertIn("missing_dep", {error["code"] for error in result["structural_errors"]})


    def test_required_string_fields_reject_null_values(self):
        reg = self.sample_registry()
        reg["tasks"][1]["owner"] = None

        errors = self.mod.validate_registry(reg)
        self.assertIn("bad_field_type", {error["code"] for error in errors})

        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual(result["selected"], [])
        self.assertIn("bad_field_type", {error["code"] for error in result["structural_errors"]})

    def test_dependency_cycles_and_self_dependencies_are_rejected(self):
        reg = self.sample_registry()
        reg["tasks"][0]["depends_on"] = ["B"]
        errors = self.mod.validate_registry(reg)
        self.assertIn("dependency_cycle", {error["code"] for error in errors})
        result = self.mod.compute_next(reg, max_agents=3)
        self.assertEqual(result["selected"], [])

        self_cycle = self.sample_registry()
        self_cycle["tasks"][1]["depends_on"] = ["B"]
        self.assertIn(
            "dependency_cycle",
            {error["code"] for error in self.mod.validate_registry(self_cycle)},
        )


if __name__ == "__main__":
    unittest.main()
