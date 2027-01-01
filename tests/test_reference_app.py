import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class RefAppTests(unittest.TestCase):
    def test_manifest_and_source(self):
        b=ROOT/"examples"/"reference-app"
        m=json.loads((b/"app.json").read_text())
        self.assertEqual(m["name"],"nova-reference-app")
        self.assertTrue((b/"main.nova").exists())
if __name__=='__main__': unittest.main()
