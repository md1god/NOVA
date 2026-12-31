import unittest

from nova.ffi.python import PythonBinding


class PythonBindingTests(unittest.TestCase):
    def test_valid(self):
        PythonBinding('nova.runtime', 'run_module', '(module,inputs)->result', 'copied', 'exception').validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            PythonBinding('m','f','sig','owned','exception').validate()


if __name__ == '__main__':
    unittest.main()
