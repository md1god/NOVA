import unittest
from nova.minilang import compile_expression_program
from nova.core import execute_module

class MiniLangTests(unittest.TestCase):
    def test_compile_and_run(self):
        m = compile_expression_program('a = 7\nb = 6\n(a + b) * 3\n')
        self.assertEqual(execute_module(m)['result'], 39)
    def test_sub_mul(self):
        m = compile_expression_program('x = 10\ny = 4\nx - y * 2\n')
        self.assertEqual(execute_module(m)['result'], 2)

if __name__ == '__main__':
    unittest.main()
