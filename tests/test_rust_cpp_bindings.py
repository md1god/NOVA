import unittest
from nova.ffi.rust import RustBinding
from nova.ffi.cpp import CppBinding

class RustCppBindingsTests(unittest.TestCase):
    def test_rust_contract(self):
        b=RustBinding(symbol='nova_add', signature='a:i32,b:i32)->i32', ownership='borrowed', error_mode='result')
        b.validate()
        self.assertEqual(b.ownership,'borrowed')
    def test_cpp_contract(self):
        b=CppBinding(symbol='nova_add', signature='int nova_add(int a,int b)', ownership='caller-owns', error_mode='no-throw')
        b.validate()
        self.assertEqual(b.error_mode,'no-throw')
    def test_invalid_rejected(self):
        with self.assertRaises(ValueError):
            RustBinding('x','int x','bad','result').validate()
        with self.assertRaises(ValueError):
            CppBinding('x','int x()','caller-owns','bad').validate()

if __name__ == '__main__':
    unittest.main()
