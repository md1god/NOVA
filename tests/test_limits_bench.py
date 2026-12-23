import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LimitsBenchmarkTests(unittest.TestCase):
    def test_smoke_run_reports_all_workloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "limits.json"
            run = subprocess.run(
                [sys.executable, str(ROOT / "benchmarks" / "limits_bench.py"),
                 "--smoke", "--repeats", "1", "--warmup", "0", "--json", str(out)],
                capture_output=True, text=True,
                env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            report = json.loads(out.read_text(encoding="utf-8"))
        self.assertTrue(report["environment"]["smoke"])
        self.assertEqual(
            set(report["workloads"]),
            {"parse_text_limit", "validate_total_limit", "reject_node_limit",
             "reject_total_limit", "interpret_limit", "array_sum_limit"},
        )
        for data in report["workloads"].values():
            self.assertEqual(data["timings"]["samples"], 1)
            self.assertGreaterEqual(data["timings"]["median_ms"], 0.0)
            self.assertGreater(data["tracemalloc_peak_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
