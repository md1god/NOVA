import unittest
from nova.text import parse_text
from nova.errors import NovaError

class TextNoShadowingTests(unittest.TestCase):
    def test_const_cannot_reuse_input_name(self):
        src = "module m\ngraph main {\n  input x: i32\n  x: i32 = const 1\n  out y = x\n}\n"
        with self.assertRaises(NovaError) as ctx:
            parse_text(src)
        self.assertIn("duplicate graph value name", str(ctx.exception))

    def test_node_cannot_reuse_input_name(self):
        src = "module m\ngraph main {\n  input x: i32\n  x: i32 = core.i32.add.checked(left: x, right: x)\n  out y = x\n}\n"
        with self.assertRaises(NovaError):
            parse_text(src)

    def test_input_cannot_reuse_node_name(self):
        src = "module m\ngraph main {\n  x: i32 = const 1\n  input x: i32\n  out y = x\n}\n"
        with self.assertRaises(NovaError):
            parse_text(src)

if __name__ == '__main__':
    unittest.main()

class TextGeneratedNameCollisionTests(unittest.TestCase):
    def test_user_name_collides_with_generated_match_node(self):
        src = """
enum A {
  X
  Y
}
graph main {
  p: i32 = const 0
  __match_r_tag_X: i32 = const 9
  r: i32 = match p {
    X => 1
    Y => 2
  }
  out o = r
}
"""
        with self.assertRaises(NovaError) as ctx:
            parse_text(src)
        self.assertIn("duplicate graph value name", str(ctx.exception))

class TextHandleCollisionTests(unittest.TestCase):
    def test_handle_result_cannot_reuse_existing_name(self):
        src = """
module m
enum MathErr {
  DivByZero
}
fn safe_div(a: i32, b: i32) -> i32 fails MathErr {
  zero: i32 = const 0
  is_zero: bool = core.i32.eq(left: b, right: zero)
  when is_zero fail DivByZero
  r: i32 = core.i32.div.checked(left: a, right: b)
  return r
}
graph main {
  x: i32 = const 10
  y: i32 = const 2
  r: i32 = const 0
  r: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
  }
  out result = r
}
"""
        with self.assertRaises(NovaError) as ctx:
            parse_text(src)
        self.assertIn("duplicate graph value name", str(ctx.exception))
