"""Compatibility baseline freeze tests (U0-3).

Verifies that the recorded v0.1 compatibility baseline matches the current
conformance corpus and that interpreter/python backends still reproduce the
recorded baseline results. The baseline is a freeze artifact: intentional
behavior changes must update the baseline manifest deliberately.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from nova.conformance import Skipped, load_cases, run_case
from nova.core import execute_module
from nova.pybackend import execute_module_compiled

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / "conformance" / "compatibility-baseline" / "v0.1-baseline.json"
CONFORMANCE_ROOT = ROOT / "conformance"


def _load_baseline() -> dict:
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def _case_inventory(root: Path) -> list[dict]:
    cases = load_cases(root)
    inventory = []
    for case in sorted(cases, key=lambda c: (c.kind, c.name)):
        inventory.append(
            {
                "name": case.name,
                "kind": case.kind,
                "path": str(case.path.relative_to(root)).replace("\\", "/"),
                "expect_error": case.expected.get("error"),
            }
        )
    return inventory


def _run_backend(name: str, executor) -> dict:
    cases = load_cases(CONFORMANCE_ROOT)
    results = []
    counts = {"total": 0, "passed": 0, "unsupported": 0, "failed": 0}
    for case in sorted(cases, key=lambda c: (c.kind, c.name)):
        counts["total"] += 1
        entry = {"name": case.name, "kind": case.kind, "status": "passed"}
        try:
            run_case(case, executor)
            counts["passed"] += 1
        except Skipped as e:
            entry["status"] = "unsupported"
            entry["message"] = str(e)
            counts["unsupported"] += 1
        except Exception as e:  # noqa: BLE001 - baseline test must report any mismatch
            entry["status"] = "failed"
            entry["message"] = f"{type(e).__name__}: {e}"
            counts["failed"] += 1
        results.append(entry)
    return {"backend": name, "counts": counts, "cases": results}


class CompatibilityBaselineArtifactTests(unittest.TestCase):
    def test_baseline_file_exists_and_has_required_shape(self):
        self.assertTrue(BASELINE_PATH.exists(), f"missing {BASELINE_PATH}")
        baseline = _load_baseline()
        self.assertEqual(baseline["schema"], "nova.compatibility-baseline/0.1")
        self.assertEqual(baseline["package_version"], "0.1.0")
        self.assertRegex(baseline["baseline_commit"], r"^[0-9a-f]{40}$")
        self.assertIn("recorded_at", baseline)
        self.assertIn("environment", baseline)
        for key in ("python", "platform", "machine"):
            self.assertTrue(baseline["environment"].get(key))
        self.assertIn("conformance", baseline)
        self.assertIn("manifest", baseline["conformance"])
        self.assertIn("runs", baseline["conformance"])

    def test_baseline_doc_matches_manifest_counts_and_references(self):
        baseline = _load_baseline()
        doc = (ROOT / "benchmarks" / "COMPATIBILITY-BASELINE.md").read_text(encoding="utf-8")
        manifest = baseline["conformance"]["manifest"]
        total = manifest["case_count"]
        valid = manifest["kind_counts"]["valid"]
        invalid = manifest["kind_counts"]["invalid"]
        self.assertEqual(total, valid + invalid)
        self.assertIn(f"**{total}** total (**{valid} valid**, **{invalid} invalid**)", doc)
        for backend in ("interpreter", "python", "wasm"):
            self.assertIn(
                f'conformance/compatibility-baseline/v0.1-baseline.json',
                doc,
            )
            self.assertIn(backend, doc.lower())
        runs = baseline["conformance"]["runs"]
        interp = runs["interpreter"]["counts"]
        py = runs["python"]["counts"]
        wasm = runs["wasm"]["counts"]
        self.assertIn(f"**{interp['passed']} passed / {interp['unsupported']} unsupported / {interp['failed']} failed**", doc)
        self.assertIn(f"**{py['passed']} passed / {py['unsupported']} unsupported / {py['failed']} failed**", doc)
        self.assertIn(f"**{wasm['passed']} passed / {wasm['unsupported']} unsupported / {wasm['failed']} failed**", doc)
        self.assertIn(baseline["baseline_commit"], doc)
        self.assertIn(baseline["package_version"], doc)

    def test_baseline_manifest_matches_current_conformance_inventory(self):
        baseline = _load_baseline()
        manifest = baseline["conformance"]["manifest"]
        actual = _case_inventory(CONFORMANCE_ROOT)
        self.assertEqual(manifest["schema"], "nova.conformance-manifest/0.1")
        self.assertEqual(manifest["root"], "conformance")
        self.assertEqual(manifest["case_count"], len(actual))
        self.assertEqual(manifest["cases"], actual)
        self.assertEqual(
            manifest["kind_counts"],
            {
                "valid": sum(1 for c in actual if c["kind"] == "valid"),
                "invalid": sum(1 for c in actual if c["kind"] == "invalid"),
            },
        )
        # Sanity: the v0.1 baseline is non-trivial.
        self.assertGreaterEqual(manifest["kind_counts"]["valid"], 50)
        self.assertGreaterEqual(manifest["kind_counts"]["invalid"], 50)
        # Every manifest case exists on disk; valid cases have an expected.json.
        for case in manifest["cases"]:
            case_path = CONFORMANCE_ROOT / case["path"]
            self.assertTrue(case_path.exists(), case["path"])
            if case["kind"] == "valid":
                self.assertTrue(case_path.with_suffix(".expected.json").exists(), case["path"])
                self.assertIsNone(case["expect_error"])
            else:
                self.assertTrue(case["expect_error"], case["name"])

    def test_recorded_runs_cover_manifest_and_have_no_failures(self):
        baseline = _load_baseline()
        manifest_cases = baseline["conformance"]["manifest"]["cases"]
        expected_keys = [(c["kind"], c["name"]) for c in manifest_cases]
        runs = baseline["conformance"]["runs"]
        for backend in ("interpreter", "python", "wasm"):
            self.assertIn(backend, runs, f"missing run for {backend}")
            run = runs[backend]
            self.assertEqual(run.get("backend"), backend)
            if backend == "wasm" and not run.get("available", True) and "counts" not in run:
                # wasm unavailable in recording environment: must be explicit.
                self.assertTrue(run.get("error"))
                continue
            counts = run["counts"]
            self.assertEqual(counts["total"], len(expected_keys))
            self.assertEqual(counts["failed"], 0)
            self.assertEqual(counts["total"], counts["passed"] + counts["unsupported"] + counts["failed"])
            got_keys = [(c["kind"], c["name"]) for c in run["cases"]]
            self.assertEqual(got_keys, expected_keys)
            statuses = {c["status"] for c in run["cases"]}
            self.assertTrue(statuses.issubset({"passed", "unsupported"}))
            # No case may be recorded as passed/unsupported without a matching status count.
            self.assertEqual(counts["passed"], sum(1 for c in run["cases"] if c["status"] == "passed"))
            self.assertEqual(counts["unsupported"], sum(1 for c in run["cases"] if c["status"] == "unsupported"))

    def test_interpreter_and_python_reproduce_recorded_baseline(self):
        baseline = _load_baseline()
        runs = baseline["conformance"]["runs"]
        for backend, executor in (("interpreter", execute_module), ("python", execute_module_compiled)):
            recorded = runs[backend]
            current = _run_backend(backend, executor)
            self.assertEqual(current["counts"], recorded["counts"], backend)
            # Compare status per case (ignore message text which may vary by environment/path).
            current_status = [(c["kind"], c["name"], c["status"]) for c in current["cases"]]
            recorded_status = [(c["kind"], c["name"], c["status"]) for c in recorded["cases"]]
            self.assertEqual(current_status, recorded_status, backend)


class CompatibilityBaselineWasmTests(unittest.TestCase):
    def test_wasm_reproduces_recorded_baseline_when_available(self):
        baseline = _load_baseline()
        recorded = baseline["conformance"]["runs"]["wasm"]
        try:
            from nova import wasm
        except Exception as e:  # noqa: BLE001
            self.skipTest(f"wasm module unavailable: {e}")
        if wasm.node_path() is None:
            self.skipTest("node is not installed (required for wasm baseline check)")
        if not recorded.get("available", True) and "counts" not in recorded:
            self.skipTest(f"baseline recorded wasm as unavailable: {recorded.get('error')}")
        current = _run_backend("wasm", wasm.execute_module_wasm)
        self.assertEqual(current["counts"], recorded["counts"])
        current_status = [(c["kind"], c["name"], c["status"]) for c in current["cases"]]
        recorded_status = [(c["kind"], c["name"], c["status"]) for c in recorded["cases"]]
        self.assertEqual(current_status, recorded_status)


if __name__ == "__main__":
    unittest.main()