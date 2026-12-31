import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks" / "hardware-workloads" / "workloads.json"
REPORT = ROOT / "benchmarks" / "hardware-workloads" / "REPORT.md"
REPORT_JSON = ROOT / "benchmarks" / "hardware-workloads" / "report.json"
ANALYZE = ROOT / "benchmarks" / "hardware-workloads" / "analyze.py"


class HardwareWorkloadAnalysisTests(unittest.TestCase):
    def test_manifest_references_real_files(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "nova-hardware-workloads")
        self.assertGreaterEqual(len(manifest["workloads"]), 10)
        seen = set()
        for entry in manifest["workloads"]:
            path = entry["path"]
            self.assertNotIn(path, seen)
            seen.add(path)
            self.assertTrue((ROOT / path).exists(), path)
            self.assertFalse(path.endswith(".expected.json"))

    def test_report_matches_manifest_and_has_stable_hot_ops(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        report = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(report["workload_count"], len(manifest["workloads"]))
        self.assertEqual(report["missing"], [])
        self.assertGreater(report["distinct_ops"], 0)
        self.assertGreater(report["total_nodes"], 0)
        # each hot op row is (op, static_count, prevalence)
        self.assertTrue(all(len(row) == 3 for row in report["hot_ops"]))
        # prevalence must be bounded by workload count
        for op, count, prev in report["hot_ops"]:
            self.assertTrue(op.startswith("core."))
            self.assertGreater(count, 0)
            self.assertGreater(prev, 0)
            self.assertLessEqual(prev, report["workload_count"])
        # stable/high-prevalence ops should include basic arithmetic/const/input
        top_ops = {row[0] for row in report["hot_ops"][:10]}
        self.assertTrue({"core.const", "core.input"} & top_ops)
        text = REPORT.read_text(encoding="utf-8")
        self.assertIn("Stable hot operations", text)
        self.assertIn("euler_primes", text)  # transparency about dominant workload

    def test_analyzer_is_deterministic(self):
        r1 = subprocess.run([sys.executable, str(ANALYZE)], cwd=str(ROOT), capture_output=True, text=True, check=True)
        report1 = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        r2 = subprocess.run([sys.executable, str(ANALYZE)], cwd=str(ROOT), capture_output=True, text=True, check=True)
        report2 = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(report1, report2)
        self.assertIn("workload_count", r1.stdout)
        self.assertIn("workload_count", r2.stdout)


if __name__ == "__main__":
    unittest.main()

