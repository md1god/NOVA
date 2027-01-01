import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class DomainPackagesTests(unittest.TestCase):
    def test_science_package(self):
        d=json.loads((ROOT/"packages/science/nova.package.json").read_text())
        self.assertEqual(d["domain"],"science")
        self.assertIn("nova.study", d["modules"])
    def test_engineering_package(self):
        d=json.loads((ROOT/"packages/engineering/nova.package.json").read_text())
        self.assertEqual(d["domain"],"engineering")
        self.assertIn("nova.signal", d["modules"])
if __name__=='__main__': unittest.main()
