import unittest

from nova.ffi.js import JsBinding


class JsBindingTests(unittest.TestCase):
    def test_valid(self):
        JsBinding('runModule', '(bytes,inputs)=>result', 'copied', 'throw').validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            JsBinding('x','s','bad','throw').validate()


if __name__ == '__main__':
    unittest.main()
