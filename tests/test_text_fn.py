import unittest
from nova.text import parse_text
from nova.core import execute_module
from nova.errors import NovaError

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

    def test_fn_inline_does_not_collide_with_caller_suffix_name(self):
        # The intermediate local `tmp` in f used to be renamed to `call__tmp`,
        # colliding with an existing caller node of that name.
        src = """
module m
fn f(x: i32) -> i32 {
  tmp: i32 = core.i32.add.checked(left: x, right: x)
  r: i32 = core.i32.add.checked(left: tmp, right: tmp)
  return r
}
graph main {
  call__tmp: i32 = const 3
  call: i32 = f(x: call__tmp)
  out result = call
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 12})

    def test_old_program_byte_identical(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        m1 = parse_text(src)
        m2 = parse_text(src)
        import json
        self.assertEqual(json.dumps(m1, sort_keys=True), json.dumps(m2, sort_keys=True))

    def test_fn_scope_and_types_are_enforced(self):
        graph = "graph main {\n  secret: i32 = const 100\n  flag: bool = const true\n  r: i32 = f(a: %s)\n  out result = r\n}\n"
        body = "module m\nfn f(a: i32) -> i32 {\n%s\n}\n"
        good = "  c: i32 = const 7\n  return c"
        bad = {
            "reads caller value": ("  c: i32 = core.i32.add.checked(left: a, right: secret)\n  return c", "secret"),
            "wrong return type": ("  c: bool = core.i32.eq(left: a, right: a)\n  return c", "secret"),
            "garbage line": ("  this is nonsense\n  return a", "secret"),
            "wrong argument type": (good, "flag"),
            "unknown argument": (good, "nothing"),
        }
        for name, (fn_body, arg) in bad.items():
            with self.subTest(name), self.assertRaises(NovaError):
                parse_text(body % fn_body + graph % arg)
        out = execute_module(parse_text(body % good + graph % "secret"), "main", {}, {})
        self.assertEqual(out["result"], 7)

if __name__ == "__main__":
    unittest.main()
