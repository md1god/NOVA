import json
import unittest
from pathlib import Path

from nova.mobile import MobileTarget

ROOT = Path(__file__).resolve().parents[1]


class MobileTests(unittest.TestCase):
    def test_target(self):
        MobileTarget('android', 'arm64-v8a', '24').validate()
        with self.assertRaises(ValueError):
            MobileTarget('web', 'wasm', '1').validate()

    def test_manifest(self):
        m = json.loads((ROOT / 'templates/mobile/manifest.json').read_text())
        self.assertEqual(m['status'], 'scaffold')


if __name__ == '__main__':
    unittest.main()
