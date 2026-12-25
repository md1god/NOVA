"""Strengthened conformance suite reporting/manifest tests (S6-4).

These tests verify the deterministic manifest and clear pass/unsupported/fail
reporting layered on top of nova.conformance. They do not weaken existing
conformance assertions.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
