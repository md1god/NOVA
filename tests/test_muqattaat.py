import json
import unittest
from pathlib import Path

from nova.receipt import verify_receipt

DIR = Path(__file__).resolve().parent.parent / "examples" / "experiments" / "muqattaat"


class Muqattaat(unittest.TestCase):
    def test_receipt_replays_and_report_matches(self):
        receipt = json.loads((DIR / "muqattaat.receipt.json").read_text())
        self.assertEqual(verify_receipt(receipt), [])
        report = json.loads((DIR / "report.json").read_text())
        result = receipt["result"]
        self.assertEqual(report["letters_tested"], len(result["frequency_p"]))
        for k, row in enumerate(report["rows"]):
            self.assertEqual(row["frequency"]["bh"], result["frequency_bh"][k])
            self.assertEqual(row["lead"], all(row[v]["bh"] <= 0.05 for v in ("frequency", "presence", "frequency_strict")))
        self.assertEqual(report["leads"], [r["letter"] for r in report["rows"] if r["lead"]])


if __name__ == "__main__":
    unittest.main()
