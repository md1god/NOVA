import unittest
from nova.ffi.codegen import FnSig, c_header
class FfiCodegenTests(unittest.TestCase):
    def test_header(self):
        self.assertEqual(c_header(FnSig('add','int',(('a','int'),('b','int')))),'int add(int a, int b);')
    def test_bad(self):
        with self.assertRaises(ValueError): c_header(FnSig('bad-name','int',()))
if __name__=='__main__': unittest.main()
