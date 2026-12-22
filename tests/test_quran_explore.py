import json
import unittest
from pathlib import Path

from nova.receipt import verify_receipt

DIR = Path(__file__).resolve().parent.parent / "examples" / "experiments" / "quran-explore"


class QuranExplore(unittest.TestCase):
    def test_receipts_replay_and_report_is_consistent(self):
        for stage in ("stage1_discovery", "stage2_holdout"):
            receipt = json.loads((DIR / f"{stage}.receipt.json").read_text())
            self.assertEqual(verify_receipt(receipt), [], stage)
        report = json.loads((DIR / "report.json").read_text())
        stage1 = json.loads((DIR / "stage1_discovery.receipt.json").read_text())["result"]
        self.assertEqual(report["tests_run"], len(stage1["p"]))
        self.assertEqual(report["discovery_candidates"], sum(q <= 0.05 for q in stage1["bh"]))
        self.assertEqual(report["confirmed"], sum(r["confirmed"] for r in report["rows"]))
        self.assertTrue(all(r["bh_discovery"] <= 0.05 for r in report["rows"]))


if __name__ == "__main__":
    unittest.main()
