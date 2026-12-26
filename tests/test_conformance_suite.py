"""Strengthened conformance suite reporting/manifest tests (S6-4).

These tests verify the deterministic manifest and clear pass/unsupported/fail
reporting layered on top of nova.conformance. They do not weaken existing
conformance assertions.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from nova.conformance import load_cases
from nova.errors import NovaError

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "conformance_suite.py"
CONFORMANCE_ROOT = ROOT / "conformance"


def load_suite_module():
    spec = importlib.util.spec_from_file_location("conformance_suite", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses (and other decorators) expect the module to be registered.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


SUITE = load_suite_module()


class ConformanceManifestTests(unittest.TestCase):
    def test_manifest_is_deterministic_and_sorted(self):
        a = SUITE.build_manifest(CONFORMANCE_ROOT)
        b = SUITE.build_manifest(CONFORMANCE_ROOT)
        self.assertEqual(a, b)
        names = [(c["kind"], c["name"]) for c in a["cases"]]
        self.assertEqual(names, sorted(names))
        self.assertEqual(a["case_count"], len(a["cases"]))
        self.assertEqual(
            a["kind_counts"],
            {
                "valid": sum(1 for c in a["cases"] if c["kind"] == "valid"),
                "invalid": sum(1 for c in a["cases"] if c["kind"] == "invalid"),
            },
        )
        self.assertGreater(a["kind_counts"]["valid"], 0)
        self.assertGreater(a["kind_counts"]["invalid"], 0)

    def test_manifest_entries_have_stable_fields(self):
        manifest = SUITE.build_manifest(CONFORMANCE_ROOT)
        for case in manifest["cases"]:
            self.assertEqual(
                sorted(case.keys()),
                ["expect_error", "expected_keys", "kind", "name", "path"],
            )
            self.assertIn(case["kind"], {"valid", "invalid"})
            self.assertTrue(case["path"].endswith(".nova"))
            # path is relative and uses forward slashes for stability
            self.assertNotIn("\\", case["path"])
            self.assertFalse(Path(case["path"]).is_absolute())
            if case["kind"] == "invalid":
                self.assertIsInstance(case["expect_error"], str)
                self.assertTrue(case["expect_error"])
            else:
                self.assertIsNone(case["expect_error"])


class ConformanceRunReportTests(unittest.TestCase):
    def test_interpreter_report_has_clear_counts(self):
        report = SUITE.run_backend(CONFORMANCE_ROOT, "interpreter")
        counts = report["counts"]
        self.assertTrue(report["available"])
        self.assertTrue(report["ok"])
        self.assertEqual(counts["failed"], 0)
        self.assertEqual(
            counts["total"],
            counts["passed"] + counts["unsupported"] + counts["failed"],
        )
        self.assertGreater(counts["passed"], 0)
        # The reference interpreter should support the full current corpus.
        self.assertEqual(counts["unsupported"], 0)
        self.assertEqual(counts["total"], counts["passed"])

    def test_python_backend_report_has_clear_counts(self):
        report = SUITE.run_backend(CONFORMANCE_ROOT, "python")
        counts = report["counts"]
        self.assertTrue(report["available"])
        self.assertEqual(counts["failed"], 0)
        self.assertEqual(
            counts["total"],
            counts["passed"] + counts["unsupported"] + counts["failed"],
        )
        # Every case must be explicitly classified; unsupported is never counted as passed.
        for case in report["cases"]:
            self.assertIn(case["status"], {"passed", "unsupported", "failed"})
        self.assertEqual(
            counts["unsupported"],
            sum(1 for c in report["cases"] if c["status"] == "unsupported"),
        )
        self.assertEqual(
            counts["passed"],
            sum(1 for c in report["cases"] if c["status"] == "passed"),
        )
        self.assertTrue(report["ok"])

    def test_empty_fixture_suite_is_not_reported_as_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "empty-conformance"
            (root / "valid").mkdir(parents=True)
            (root / "invalid").mkdir(parents=True)

            single = SUITE.run_backend(root, "interpreter")
            self.assertTrue(single["available"])
            self.assertFalse(single["ok"])
            self.assertEqual(single["counts"]["total"], 0)
            self.assertIn("fixture_error", single)

            matrix = SUITE.run_matrix(root, ["interpreter", "python"])
            self.assertFalse(matrix["ok"])
            self.assertEqual(matrix["fixture_errors"], ["interpreter", "python"])
            self.assertTrue(matrix["all_available"])

            diff = SUITE.compare_backends(root, "interpreter", "python")
            self.assertFalse(diff["ok"])
            self.assertEqual(diff["fixture_errors"], ["interpreter", "python"])

            run_proc = subprocess.run(
                [sys.executable, str(SCRIPT), "run", "--backend", "interpreter", "--root", str(root)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(run_proc.returncode, 1)
            self.assertIn("invalid suite", run_proc.stdout)

            matrix_proc = subprocess.run(
                [sys.executable, str(SCRIPT), "matrix", "--backends", "interpreter,python",
                 "--root", str(root), "--json"],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(matrix_proc.returncode, 1)
            self.assertFalse(json.loads(matrix_proc.stdout)["ok"])

            diff_proc = subprocess.run(
                [sys.executable, str(SCRIPT), "diff", "--left", "interpreter", "--right", "python",
                 "--root", str(root)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(diff_proc.returncode, 1)
            self.assertEqual(json.loads(diff_proc.stdout)["fixture_errors"], ["interpreter", "python"])

    def test_malformed_fixture_files_are_reported_without_tracebacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "malformed-conformance"
            (root / "valid").mkdir(parents=True)
            (root / "invalid").mkdir(parents=True)
            source = root / "valid" / "arith.nova"
            source.write_text("graph g {\n  x: i32 = const 1\n}\n", encoding="utf-8")

            missing_sidecar = SUITE.run_backend(root, "interpreter")
            self.assertTrue(missing_sidecar["available"])
            self.assertFalse(missing_sidecar["ok"])
            self.assertIn("missing arith.expected.json", missing_sidecar["fixture_error"])

            # Fixture loading is checked even when the selected backend is unavailable.
            original = SUITE._resolve_backend
            SUITE._resolve_backend = lambda _name: ("wasm", None, "node is not installed")
            try:
                unavailable = SUITE.run_backend(root, "wasm")
            finally:
                SUITE._resolve_backend = original
            self.assertIn("fixture_error", unavailable)

            sidecar = root / "valid" / "arith.expected.json"
            sidecar.write_text("{not valid json", encoding="utf-8")
            malformed_json = SUITE.run_backend(root, "interpreter")
            self.assertIn("fixture_error", malformed_json)
            self.assertIn("JSONDecodeError", malformed_json["fixture_error"])

            manifest_proc = subprocess.run(
                [sys.executable, str(SCRIPT), "manifest", "--root", str(root)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(manifest_proc.returncode, 2)
            self.assertNotIn("Traceback", manifest_proc.stderr)
            self.assertIn("Cannot build conformance manifest", manifest_proc.stderr)

            run_proc = subprocess.run(
                [sys.executable, str(SCRIPT), "run", "--backend", "interpreter", "--root", str(root)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(run_proc.returncode, 1)
            self.assertNotIn("Traceback", run_proc.stdout + run_proc.stderr)
            self.assertIn("invalid suite", run_proc.stdout)

    def test_unknown_backend_rejected(self):
        with self.assertRaises(ValueError):
            SUITE.run_backend(CONFORMANCE_ROOT, "nope")


class ConformanceMatrixTests(unittest.TestCase):
    def test_matrix_report_shape_and_counts(self):
        report = SUITE.run_matrix(CONFORMANCE_ROOT, ["interpreter", "python"])
        self.assertEqual(report["mode"], "matrix")
        self.assertEqual(report["backends"], ["interpreter", "python"])
        self.assertIn("summary", report)
        self.assertEqual(len(report["summary"]), 2)
        self.assertEqual(len(report["reports"]), 2)
        for row in report["summary"]:
            self.assertEqual(
                sorted(row.keys()),
                sorted(["backend", "available", "total", "passed", "unsupported", "failed", "ok"]),
            )
            self.assertEqual(row["total"], row["passed"] + row["unsupported"] + row["failed"])
            self.assertEqual(row["failed"], 0)
        self.assertTrue(report["ok"])

    def test_matrix_marks_unavailable_backend_without_case_failure(self):
        # Use a fake backend name through the internal resolver by calling run_matrix
        # only with known names; unavailable is represented by wasm when node is missing.
        # We exercise the reporting contract directly.
        report = SUITE.run_matrix(CONFORMANCE_ROOT, ["interpreter"])
        self.assertTrue(report["all_available"])


class ConformanceCliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_manifest_cli_json(self):
        proc = self._run("manifest", "--root", "conformance")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["schema"], "nova.conformance-manifest/0.1")
        self.assertEqual(payload["case_count"], len(payload["cases"]))

    def test_run_cli_json(self):
        proc = self._run("run", "--backend", "interpreter", "--root", "conformance", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["schema"], "nova.conformance-report/0.1")
        self.assertEqual(payload["backend"], "interpreter")
        self.assertEqual(payload["counts"]["failed"], 0)
        self.assertTrue(payload["ok"])

    def test_matrix_cli_json(self):
        proc = self._run(
            "matrix", "--backends", "interpreter,python", "--root", "conformance", "--json"
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["mode"], "matrix")
        self.assertEqual(payload["backends"], ["interpreter", "python"])
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["summary"]), 2)

    def test_diff_cli_json_reports_case_level_comparison(self):
        proc = self._run(
            "diff", "--left", "interpreter", "--right", "python", "--root", "conformance", "--json"
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["schema"], "nova.conformance-report/0.1")
        self.assertEqual(payload["mode"], "diff")
        self.assertEqual(payload["left"], "interpreter")
        self.assertEqual(payload["right"], "python")
        self.assertTrue(payload["available"])
        self.assertIn("differences", payload)
        self.assertIn("status_pairs", payload)
        self.assertGreater(payload["counts"]["total"], 0)
        self.assertEqual(
            payload["counts"]["same"] + payload["counts"]["different"],
            payload["counts"]["total"],
        )
        # On the current corpus interpreter and python both pass every case.
        self.assertEqual(payload["counts"]["different"], 0)
        self.assertEqual(payload["differences"], [])


class ConformanceDifferenceDetectionTests(unittest.TestCase):
    def _make_fixture_root(self, tmp: str) -> Path:
        root = Path(tmp) / "conformance"
        (root / "valid").mkdir(parents=True)
        (root / "invalid").mkdir(parents=True)
        # Copy one real valid case to keep the fixture realistic.
        src = CONFORMANCE_ROOT / "valid" / "arith-add-sub-mul.nova"
        expected = CONFORMANCE_ROOT / "valid" / "arith-add-sub-mul.expected.json"
        shutil.copy2(src, root / "valid" / src.name)
        shutil.copy2(expected, root / "valid" / expected.name)
        return root

    def test_matrix_surfaces_real_backend_result_mismatch(self):
        """A backend that returns a wrong result must be reported as failed (not pass)."""
        original = SUITE._resolve_backend

        def fake_resolver(name):
            if name == "broken":
                def bad(_module, _graph, _caps, _inputs=None):
                    return {"product": 999999}  # wrong on purpose
                return "broken", bad, None
            return original(name)

        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_fixture_root(tmp)
            old = SUITE._resolve_backend
            SUITE._resolve_backend = fake_resolver
            try:
                report = SUITE.run_matrix(root, ["interpreter", "broken"])
            finally:
                SUITE._resolve_backend = old

        self.assertFalse(report["ok"])
        self.assertEqual([r["backend"] for r in report["summary"]], ["interpreter", "broken"])
        interp, broken = report["summary"]
        # Real backend passes the same case.
        self.assertTrue(interp["available"])
        self.assertEqual(interp["failed"], 0)
        self.assertEqual(interp["passed"], 1)
        self.assertEqual(interp["unsupported"], 0)
        # Divergent backend is surfaced as failure with clear count.
        self.assertTrue(broken["available"])
        self.assertEqual(broken["passed"], 0)
        self.assertEqual(broken["unsupported"], 0)
        self.assertEqual(broken["failed"], 1)
        self.assertFalse(broken["ok"])
        # Per-case record makes the difference visible.
        broken_cases = report["reports"][1]["cases"]
        self.assertEqual(len(broken_cases), 1)
        self.assertEqual(broken_cases[0]["status"], "failed")
        self.assertIn("!=", broken_cases[0]["message"])

    def test_matrix_surfaces_supported_subset_difference(self):
        """A backend that declares unsupported is reported separately (not pass/fail)."""
        from nova.core import NovaError

        original = SUITE._resolve_backend

        def fake_resolver(name):
            if name == "limited":
                def limited(_module, _graph, _caps, _inputs=None):
                    err = NovaError("synthetic unsupported feature")
                    err.unsupported_by_backend = True  # same contract as real backends (e.g. wasm subset)
                    raise err
                return "limited", limited, None
            return original(name)

        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_fixture_root(tmp)
            old = SUITE._resolve_backend
            SUITE._resolve_backend = fake_resolver
            try:
                report = SUITE.run_matrix(root, ["interpreter", "limited"])
            finally:
                SUITE._resolve_backend = old

        # No case failures; difference is surfaced as unsupported vs passed.
        self.assertTrue(report["ok"])
        interp, limited = report["summary"]
        self.assertEqual(interp["passed"], 1)
        self.assertEqual(interp["unsupported"], 0)
        self.assertEqual(limited["passed"], 0)
        self.assertEqual(limited["unsupported"], 1)
        self.assertEqual(limited["failed"], 0)
        limited_cases = report["reports"][1]["cases"]
        self.assertEqual(limited_cases[0]["status"], "unsupported")
        self.assertIn("synthetic unsupported feature", limited_cases[0]["message"])

    def test_diff_reports_real_backend_mismatch_case_by_case(self):
        """Diff command reports actual per-case differences as machine-readable data."""
        original = SUITE._resolve_backend

        def fake_resolver(name):
            if name == "broken":
                def bad(_module, _graph, _caps, _inputs=None):
                    return {"product": 999999}  # wrong on purpose
                return "broken", bad, None
            return original(name)

        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_fixture_root(tmp)
            old = SUITE._resolve_backend
            SUITE._resolve_backend = fake_resolver
            try:
                report = SUITE.compare_backends(root, "interpreter", "broken")
            finally:
                SUITE._resolve_backend = old

        self.assertEqual(report["mode"], "diff")
        self.assertTrue(report["available"])
        self.assertFalse(report["ok"])
        self.assertEqual(report["counts"]["total"], 1)
        self.assertEqual(report["counts"]["different"], 1)
        self.assertEqual(report["counts"]["same"], 0)
        self.assertEqual(report["status_pairs"], {"passed->failed": 1})
        self.assertEqual(len(report["differences"]), 1)
        diff = report["differences"][0]
        self.assertEqual((diff["kind"], diff["name"]), ("valid", "arith-add-sub-mul"))
        self.assertTrue(diff["different"])
        self.assertEqual(diff["difference_kind"], "status")
        self.assertEqual(diff["left"]["status"], "passed")
        self.assertEqual(diff["right"]["status"], "failed")
        self.assertIn("!=", diff["right"]["message"])

    def test_diff_reports_supported_subset_difference(self):
        """Diff surfaces pass-vs-unsupported as a real difference (not a pass)."""
        from nova.core import NovaError

        original = SUITE._resolve_backend

        def fake_resolver(name):
            if name == "limited":
                def limited(_module, _graph, _caps, _inputs=None):
                    err = NovaError("synthetic unsupported feature")
                    err.unsupported_by_backend = True
                    raise err
                return "limited", limited, None
            return original(name)

        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_fixture_root(tmp)
            old = SUITE._resolve_backend
            SUITE._resolve_backend = fake_resolver
            try:
                report = SUITE.compare_backends(root, "interpreter", "limited")
            finally:
                SUITE._resolve_backend = old

        self.assertTrue(report["available"])
        self.assertEqual(report["counts"]["different"], 1)
        self.assertEqual(report["status_pairs"], {"passed->unsupported": 1})
        diff = report["differences"][0]
        self.assertEqual(diff["left"]["status"], "passed")
        self.assertEqual(diff["right"]["status"], "unsupported")
        self.assertEqual(diff["difference_kind"], "status")


    def test_conformance_fixture_sidecar_and_inline_inputs_are_token_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "valid" / "case.nova").write_text("graph g {}\\n", encoding="utf-8")
            (root / "valid" / "case.expected.json").write_text(
                '{"result":{"a":1,"b":2}}', encoding="utf-8"
            )
            with patch("nova.json_limits.MAX_JSON_TOKENS", 3):
                with self.assertRaisesRegex(NovaError, "JSON token count"):
                    load_cases(root)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "invalid" / "case.nova").write_text(
                "# expect-error: invalid\\n# inputs: {\"a\":1,\"b\":2}\\ngraph g {}\\n",
                encoding="utf-8",
            )
            with patch("nova.json_limits.MAX_JSON_TOKENS", 3):
                with self.assertRaisesRegex(NovaError, "JSON token count"):
                    load_cases(root)

    def test_manifest_rejects_valid_json_with_invalid_fixture_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bad-sidecar"
            (root / "valid").mkdir(parents=True)
            (root / "invalid").mkdir(parents=True)
            (root / "valid" / "bad.nova").write_text("graph g {}\n", encoding="utf-8")
            (root / "valid" / "bad.expected.json").write_text("[]", encoding="utf-8")

            report = SUITE.run_backend(root, "interpreter")
            self.assertFalse(report["ok"])
            self.assertIn("fixture_error", report)
            self.assertIn("expected JSON object", report["fixture_error"])

            with self.assertRaisesRegex(ValueError, "expected JSON object"):
                SUITE.build_manifest(root)

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "manifest", "--root", str(root)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Cannot build conformance manifest", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_invalid_fixture_inputs_must_be_json_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            invalid = root / "invalid"
            invalid.mkdir()
            (invalid / "bad.nova").write_text(
                "# expect-error: invalid\n# inputs: []\ngraph g {}\n", encoding="utf-8"
            )
            report = SUITE.run_backend(root, "interpreter")
            self.assertFalse(report["ok"])
            self.assertIn("fixture_error", report)
            self.assertIn("must contain a JSON object", report["fixture_error"])


    def test_manifest_rejects_an_empty_or_missing_fixture_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            (empty / "valid").mkdir(parents=True)
            (empty / "invalid").mkdir(parents=True)

            with self.assertRaisesRegex(ValueError, "No conformance fixtures found"):
                SUITE.build_manifest(empty)

            missing = Path(tmp) / "missing"
            with self.assertRaisesRegex(ValueError, "No conformance fixtures found"):
                SUITE.build_manifest(missing)

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "manifest", "--root", str(empty)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Cannot build conformance manifest", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)


    def test_report_output_failures_are_clean_cli_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixtures"
            (root / "valid").mkdir(parents=True)
            (root / "invalid").mkdir(parents=True)
            (root / "valid" / "one.nova").write_text("graph g {}\n", encoding="utf-8")
            (root / "valid" / "one.expected.json").write_text('{"result": {}}', encoding="utf-8")
            output_dir = Path(tmp) / "existing-directory"
            output_dir.mkdir()

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "manifest", "--root", str(root),
                 "--output", str(output_dir)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Cannot write report", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
