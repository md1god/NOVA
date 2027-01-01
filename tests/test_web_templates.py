import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WebTemplatesTests(unittest.TestCase):
    def test_fullstack_template_files(self):
        base = ROOT / "templates" / "web-fullstack"
        for name in ["README.md", "index.html", "app.js", "service.json"]:
            self.assertTrue((base / name).exists(), name)
        data = json.loads((base / "service.json").read_text())
        self.assertEqual(data["routes"][0]["path"], "/health")
        html = (base / "index.html").read_text()
        self.assertIn("NOVA Fullstack Template", html)


if __name__ == "__main__":
    unittest.main()
