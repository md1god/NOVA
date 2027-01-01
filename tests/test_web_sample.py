import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class WebSampleTests(unittest.TestCase):
    def test_sample_exists(self):
        b=ROOT/"examples"/"web-sample"
        self.assertTrue((b/"index.html").exists())
        d=json.loads((b/"service.json").read_text())
        self.assertEqual(d["name"],"nova-web-sample")
if __name__=='__main__': unittest.main()
