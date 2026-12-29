import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReadmeWasmClaimTests(unittest.TestCase):
    def test_readme_current_wasm_conformance_claim(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        # Current conformance corpus is 143 cases (52 valid + 91 invalid).
        # As of this review, wasm backend: 99 passed, 44 skipped, 0 failed.
        self.assertNotIn('93/129 corpus cases', readme)
        self.assertNotIn('36 unsupported cases are explicitly skipped, not counted as passes', readme)
        self.assertIn('99/143 corpus cases', readme)
        self.assertIn('44 unsupported cases are explicitly skipped, not counted as passes', readme)


if __name__ == '__main__':
    unittest.main()
