import unittest

from nova.formatter import format_text
from nova.text import parse_text


class FormatterTests(unittest.TestCase):
    def test_formats_indentation_and_trailing_space(self):
        src = "module m  \n\ngraph main {   \ninput x: i32   \ny: i32 = const 1   \nout out0 = y\n}   \n"
        out = format_text(src)
        self.assertEqual(out, "module m\n\ngraph main {\n  input x: i32\n  y: i32 = const 1\n  out out0 = y\n}\n")
        # parseable
        parse_text(out)

    def test_idempotent(self):
        src = "module m\ngraph main {\n  input x: i32\n  y: i32 = const 1\n  out out0 = y\n}\n"
        self.assertEqual(format_text(src), src)
        self.assertEqual(format_text(format_text(src)), src)

    def test_invalid_rejected(self):
        with self.assertRaises(Exception):
            format_text("module m\nnope\n")


if __name__ == '__main__':
    unittest.main()
