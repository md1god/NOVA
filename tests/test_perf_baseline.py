import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "perf_baseline.py"


def load_script():
    spec = importlib.util.spec_from_file_location("perf_baseline", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class PerfBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_script()

    def test_pinned_case_names_stable(self):
        names = [case["name"] for case in self.mod.pinned_cases()]
        self.assertEqual(names, ["i32_chain", "loop_fold_sum", "region_if", "f64_mean_variance"])

    def test_report_has_deterministic_counters_and_schema(self):
        report = self.mod.build_report(iterations=2)
        self.assertEqual(report["schema"], "nova.perf-baseline/0.1")
        self.assertTrue(report["determinism"]["pinned_inputs"])
        self.assertTrue(report["determinism"]["timing_is_environment_measurement"])
        self.assertEqual(len(report["cases"]), 4)
        for case in report["cases"]:
            self.assertEqual(case["iterations"], 2)
            self.assertEqual(len(case["samples_ns"]), 2)
            self.assertIsInstance(case["node_trace_count"], int)
            self.assertGreater(case["node_trace_count"], 0)
            self.assertRegex(case["result_digest"], r"^[0-9a-f]{64}$")
            self.assertRegex(case["inputs_digest"], r"^[0-9a-f]{64}$")
            for key in ("min", "max", "mean", "median"):
                self.assertIsInstance(case["timing_ns"][key], (int, float))
                self.assertGreaterEqual(case["timing_ns"][key], 0)

    def test_deterministic_counters_stable_across_runs(self):
        a = self.mod.build_report(iterations=1)
        b = self.mod.build_report(iterations=1)
        fa = [(c["name"], c["inputs_digest"], c["result_digest"], c["node_trace_count"]) for c in a["cases"]]
        fb = [(c["name"], c["inputs_digest"], c["result_digest"], c["node_trace_count"]) for c in b["cases"]]
        self.assertEqual(fa, fb)

    def test_cli_json_output(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--iterations", "1"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["schema"], "nova.perf-baseline/0.1")
        self.assertEqual(report["iterations"], 1)


if __name__ == "__main__":
    unittest.main()
