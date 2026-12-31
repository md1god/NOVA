import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopTemplateTests(unittest.TestCase):
    def test_manifest(self):
        m = json.loads((ROOT / 'templates/desktop/manifest.json').read_text())
        self.assertEqual(m['format'], 'nova.desktop-template/0.1')
        self.assertIn('windows', m['targets'])
        self.assertTrue((ROOT / 'templates/desktop/app.nova').exists())

    def test_readme(self):
        t = (ROOT / 'templates/desktop/README.md').read_text().lower()
        self.assertIn('windows', t)
        self.assertIn('linux', t)
        self.assertIn('macos', t)


if __name__ == '__main__':
    unittest.main()
