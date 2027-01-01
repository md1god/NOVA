import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class FpgaDecisionDocTests(unittest.TestCase):
    def test_has_decision_and_gate(self):
        t=(ROOT/"docs/hardware/fpga-decision.md").read_text(encoding="utf-8").lower()
        for m in ["do not prototype", "evidence gate", "missing for completion", "fpga/accelerator"]:
            self.assertIn(m,t)
if __name__=='__main__': unittest.main()
