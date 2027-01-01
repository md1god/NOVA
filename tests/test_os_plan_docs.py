import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class OsPlanDocsTests(unittest.TestCase):
    def test_kernel_plan_mentions_required_parts(self):
        t=(ROOT/"docs/os/kernel-prototype-plan.md").read_text(encoding="utf-8")
        for m in ["scheduler","memory management","drivers","filesystem","bootable kernel"]:
            self.assertIn(m,t.lower())
if __name__=='__main__': unittest.main()
