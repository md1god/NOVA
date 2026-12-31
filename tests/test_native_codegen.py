import json, unittest
from pathlib import Path
from nova.backends.codegen import emit_c_for_program

ROOT = Path(__file__).resolve().parents[1]

class NativeCodegenTests(unittest.TestCase):
    def test_emit_c_for_example(self):
        module = json.loads((ROOT / 'examples/add.json').read_text(encoding='utf-8'))
        r = emit_c_for_program(module, graph='main')
        self.assertEqual(r.backend, 'c-reference')
        self.assertIn('int main', r.source)
        self.assertEqual(r.graph, 'main')

if __name__ == '__main__':
    unittest.main()
