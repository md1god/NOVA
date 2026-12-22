import json
import statistics
import unittest
from pathlib import Path

from nova.receipt import verify_receipt

DIR = Path(__file__).resolve().parent.parent / "examples" / "experiments" / "muqattaat"


class Pooled(unittest.TestCase):
    def test_receipt_replays_and_report_matches(self):
        receipt = json.loads((DIR / "pooled.receipt.json").read_text())
        self.assertEqual(verify_receipt(receipt), [])
        report = json.loads((DIR / "pooled_report.json").read_text())
        for name, row in report["measures"].items():
            self.assertEqual(row["median_p"], statistics.median(receipt["result"][f"{name}_p"]))
            self.assertEqual(row["effect"], row["bh"] <= 0.05)


if __name__ == "__main__":
    unittest.main()
