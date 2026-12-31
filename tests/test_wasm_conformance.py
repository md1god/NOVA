import json, unittest
from pathlib import Path
from nova.core import execute_module
from nova.wasm import execute_module_wasm

ROOT = Path(__file__).resolve().parents[1]

class WasmConformanceTests(unittest.TestCase):
    def test_wasm_extension_fixtures_match_core(self):
        d = ROOT / 'conformance/wasm-extension'
        fixtures = sorted(d.glob('*.json'))
        self.assertTrue(fixtures)
        for p in fixtures:
            module = json.loads(p.read_text())
            expected = execute_module(module)
            got = execute_module_wasm(module)
            self.assertEqual(got, expected, p.name)

if __name__ == '__main__':
    unittest.main()
