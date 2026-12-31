import unittest

from nova.ffi.rust import RustBinding
from nova.ffi.cpp import CppBinding


class RustCppBindingTests(unittest.TestCase):
    def test_rust_binding(self):
        RustBinding('nova_add', 'fn(i32,i32)->i32', 'borrowed', 'result').validate()
        with self.assertRaises(ValueError):
            RustBinding('x', 's', 'bad', 'result').validate()

    def test_cpp_binding(self):
        CppBinding('nova_add', 'int(int,int)', 'caller-owns', 'status-code').validate()
        with self.assertRaises(ValueError):
            CppBinding('x', 's', 'caller-owns', 'throws').validate()


if __name__ == '__main__':
    unittest.main()
