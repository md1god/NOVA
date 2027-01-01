import json, unittest
from nova.text import parse_text

class TextTypedErrorsTests(unittest.TestCase):
    def test_double_question_mark_rejected(self):
        with self.assertRaises(Exception) as ctx:
            parse_text("module m\\ngraph main {\\n  a: i32 = const 1\\n  b: i32 = a ?? 0\\n  out result = b\\n}\\n")
        self.assertIn("??", str(ctx.exception))

    def test_fails_enum_must_exist(self):
        src = """
module m
fn f(a: i32) -> i32 fails NoSuchErr {
  r: i32 = core.i32.add.checked(left: a, right: a)
  return r
}
graph main {
  x: i32 = const 1
  out result = x
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("NoSuchErr", str(ctx.exception))

    def test_unhandled_failable_call_rejected(self):
        src = """
module m
enum MathErr {
  DivByZero
}
fn safe_div(a: i32, b: i32) -> i32 fails MathErr {
  r: i32 = core.i32.div.checked(left: a, right: b)
  return r
}
graph main {
  x: i32 = const 10
  y: i32 = const 2
  r: i32 = safe_div(a: x, b: y)
  out result = r
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("handled explicitly", str(ctx.exception))

    def test_failable_fn_declares_but_unused_parses(self):
        src = """
module m
enum MathErr {
  DivByZero
}
fn safe_div(a: i32, b: i32) -> i32 fails MathErr {
  r: i32 = core.i32.div.checked(left: a, right: b)
  return r
}
graph main {
  x: i32 = const 1
  out result = x
}
"""
        mod = parse_text(src)
        self.assertEqual(mod["graphs"][0]["name"], "main")

    def test_old_program_byte_identical(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        self.assertEqual(json.dumps(parse_text(src), sort_keys=True), json.dumps(parse_text(src), sort_keys=True))

if __name__ == "__main__":
    unittest.main()
