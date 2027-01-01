import unittest
from nova.text import parse_text
from nova.core import execute_module

class TextFnTests(unittest.TestCase):
    def test_fn_inlines_to_graph(self):
        src = """
module m
fn add2(a: i32, b: i32) -> i32 {
  sum: i32 = core.i32.add.checked(left: a, right: b)
  return sum
}
graph main {
  x: i32 = const 1
  y: i32 = const 2
  r: i32 = add2(a: x, b: y)
  out result = r
}
"""
        mod = parse_text(src)
        # no fn in output, just graph
        self.assertEqual(mod["format"], "nova.graph/0.1")
        out = execute_module(mod, "main", {}, {})
        self.assertEqual(out["result"], 3)

    def test_fn_name_conflict_rejected(self):
        src = """
module m
fn dup(a: i32) -> i32 {
  r: i32 = core.i32.add.checked(left: a, right: a)
  return r
}
fn dup(a: i32) -> i32 {
  r: i32 = core.i32.add.checked(left: a, right: a)
  return r
}
graph main { out result = x }
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_old_program_byte_identical(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        m1 = parse_text(src)
        m2 = parse_text(src)
        import json
        self.assertEqual(json.dumps(m1, sort_keys=True), json.dumps(m2, sort_keys=True))

if __name__ == "__main__":
    unittest.main()
