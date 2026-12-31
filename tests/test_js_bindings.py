import unittest
from pathlib import Path

from nova.ffi.javascript import JsBinding


class JsBindingTests(unittest.TestCase):
    def test_valid(self):
        JsBinding('runModule', '(bytes,inputs)=>result', 'copied', 'throw').validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            JsBinding('x','s','bad','throw').validate()

    def test_interop_js_exists(self):
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / 'web/interop.js').exists())


if __name__ == '__main__':
    unittest.main()
