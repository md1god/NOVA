import json
import unittest
from pathlib import Path

from nova.core import load_module
from nova.receipt import verify_receipt

DIR = Path(__file__).resolve().parent.parent / "examples/experiments/diabetes-scan"


class DiabetesScan(unittest.TestCase):
    def test_program_declares_adjusted_only_and_receipt_replays(self):
        module = load_module(DIR / "diabetes.nova")
        self.assertTrue(module["graphs"][0]["adjusted_only"])
        receipt = json.loads((DIR / "diabetes.receipt.json").read_text())
        self.assertEqual(verify_receipt(receipt), [])
        self.assertEqual(receipt["result"]["n_confirmed"], 6.0)
        self.assertNotIn("p", receipt["result"])  # no raw p-value is an output


if __name__ == "__main__":
    unittest.main()
