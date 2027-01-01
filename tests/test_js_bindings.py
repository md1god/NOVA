import unittest
from pathlib import Path

from nova.ffi.javascript import JsBinding

ROOT = Path(__file__).resolve().parents[1]

class JsBindingTests(unittest.TestCase):
    def test_valid(self):
        JsBinding('runModule', '(bytes,inputs)=>result', 'copied', 'throw').validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            JsBinding('x','s','bad','throw').validate()

    def test_interop_js_and_ts_exist(self):
        self.assertTrue((ROOT / 'web/interop.js').exists())
        dts = (ROOT / 'web/interop.d.ts').read_text()
        self.assertIn('export interface NovaBinding', dts)
        self.assertIn('export declare function validateBinding', dts)
        self.assertIn('export declare function describeInterop', dts)

    def test_wasm_binding_surface_exists(self):
        # WebAssembly binding surface exists in wasm module.
        self.assertTrue((ROOT / 'src/nova/wasm.py').exists())

if __name__ == '__main__':
    unittest.main()
