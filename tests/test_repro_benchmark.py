import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "repro_benchmark.py"


def load_script():
    spec = importlib.util.spec_from_file_location("repro_benchmark", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ReproBenchmarkHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_script()

    def test_pinned_case_names_stable(self):
        names = [case["name"] for case in self.mod.pinned_cases()]
        self.assertEqual(names, ["i32_chain", "loop_fold_sum", "region_if"])

    def test_report_schema_labels_and_deterministic_fields(self):
        report = self.mod.build_report(iterations=2)
        self.assertEqual(report["schema"], "nova.repro-benchmark/0.1")
        self.assertEqual(report["label"], "environment-measurement-not-cross-environment-proof")
        self.assertTrue(report["determinism"]["pinned_inputs"])
        self.assertTrue(report["determinism"]["pinned_workloads"])
        self.assertTrue(report["determinism"]["timing_fields_are_environment_measurement"])
        self.assertTrue(report["determinism"]["not_cross_environment_proof"])
        self.assertEqual(
            report["determinism"]["deterministic_fields"],
            ["name", "graph", "inputs_digest", "result_digest", "node_trace_count"],
        )
        self.assertRegex(report["deterministic_report_digest"], r"^[0-9a-f]{64}$")
        self.assertEqual(len(report["cases"]), 3)
        for case in report["cases"]:
            self.assertEqual(case["iterations"], 2)
            self.assertEqual(len(case["samples_ns"]), 2)
            self.assertGreater(case["node_trace_count"], 0)
            self.assertRegex(case["result_digest"], r"^[0-9a-f]{64}$")
            self.assertRegex(case["inputs_digest"], r"^[0-9a-f]{64}$")
            for key in ("min", "max", "mean", "median"):
                self.assertIsInstance(case["timing_ns"][key], (int, float))
                self.assertGreaterEqual(case["timing_ns"][key], 0)

    def test_deterministic_counters_and_digest_stable_across_runs(self):
        a = self.mod.build_report(iterations=1)
        b = self.mod.build_report(iterations=1)
        deterministic_a = [(c["name"], c["graph"], c["inputs_digest"], c["result_digest"], c["node_trace_count"]) for c in a["cases"]]
        deterministic_b = [(c["name"], c["graph"], c["inputs_digest"], c["result_digest"], c["node_trace_count"]) for c in b["cases"]]
        self.assertEqual(deterministic_a, deterministic_b)
        self.assertEqual(a["deterministic_report_digest"], b["deterministic_report_digest"])
        self.assertEqual(self.mod.deterministic_payload(a), self.mod.deterministic_payload(b))

    def test_cli_json_output_and_output_file(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "report.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--iterations", "1", "--output", str(out)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["schema"], "nova.repro-benchmark/0.1")
            self.assertEqual(report["iterations"], 1)
            self.assertTrue(out.exists())
            file_report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(file_report["deterministic_report_digest"], report["deterministic_report_digest"])
            self.assertEqual(self.mod.deterministic_payload(file_report), self.mod.deterministic_payload(report))

    def test_non_positive_iterations_rejected(self):
        with self.assertRaises(ValueError):
            self.mod.run_case(self.mod.pinned_cases()[0], 0)


if __name__ == "__main__":
    unittest.main()
