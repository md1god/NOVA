import json, unittest
from nova.text import parse_text
from nova.core import execute_module
from nova.errors import NovaError

class TextTypedErrorsTests(unittest.TestCase):
    def test_double_question_mark_rejected(self):
        with self.assertRaises(Exception) as ctx:
            parse_text("module m\ngraph main {\n  a: i32 = const 1\n  b: i32 = a ?? 0\n  out result = b\n}\n")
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
  zero: i32 = const 0
  is_zero: bool = core.i32.eq(left: b, right: zero)
  when is_zero fail DivByZero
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

    def test_handle_success_path(self):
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
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 5})

    def test_handle_error_path(self):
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
  y: i32 = const 0
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 99})

    def test_untaken_handler_path_never_runs(self):
        # success path: handler would trap if evaluated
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
  z: i32 = const 0
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => core.i32.div.checked(left: x, right: z)
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 5})

    def test_untaken_ok_path_never_runs(self):
        # error path: ok-path division would trap if evaluated (b is zero)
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
  y: i32 = const 0
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 77
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 77})

    def test_fn_name_cannot_collide_with_enum_name(self):
        src = """
module m
enum Foo {
  A
  B
}
fn Foo(x: i32) -> i32 {
  y: i32 = core.i32.add.checked(left: x, right: x)
  return y
}
graph main {
  a: i32 = const 1
  out result = a
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("duplicate", str(ctx.exception).lower())


    def test_handle_helper_does_not_collide_with_suffixed_ret_input_names(self):
        # input names __ret and __ret_2 must not collide with handler helper ret id.
        src = """
module m
enum E {
  Bad
}
fn f(ok: bool, v: i32) -> i32 fails E {
  when ok fail Bad
  r: i32 = core.i32.add.checked(left: v, right: v)
  return r
}
graph main {
  input __ret: bool
  input __ret_2: i32
  v: i32 = f(ok: __ret, v: __ret_2) handle {
    Bad => 99
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": True, "__ret_2": 5}), {"result": 99})
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": False, "__ret_2": 5}), {"result": 10})

    def test_fail_guard_condition_must_be_bool_at_parse(self):
        src = """
module m
enum E {
  Bad
}
fn f(v: i32) -> i32 fails E {
  when v fail Bad
  r: i32 = core.i32.add.checked(left: v, right: v)
  return r
}
graph main {
  x: i32 = const 1
  r: i32 = f(v: x) handle {
    Bad => 0
  }
  out result = r
}
"""
        with self.assertRaises(NovaError) as ctx:
            parse_text(src)
        self.assertIn("bool", str(ctx.exception))

    def test_fails_fn_body_cannot_read_caller_nodes(self):
        src = """
module m
enum E {
  Bad
}
fn f(v: i32) -> i32 fails E {
  c: i32 = core.i32.add.checked(left: v, right: secret)
  ok: bool = core.i32.eq(left: v, right: v)
  when ok fail Bad
  return c
}
graph main {
  secret: i32 = const 5
  x: i32 = const 1
  r: i32 = f(v: x) handle {
    Bad => 0
  }
  out result = r
}
"""
        with self.assertRaises(NovaError) as ctx:
            parse_text(src)
        self.assertIn("cannot use 'secret.value'", str(ctx.exception))

    def test_handle_prelude_does_not_collide_with_caller_suffix_name(self):
        # Prelude local `tmp` is lowered as `call__tmp` in the caller graph;
        # it must not collide with an existing caller node of that name.
        src = """
module m
enum E {
  Bad
}
fn g(ok: bool, v: i32) -> i32 fails E {
  tmp: i32 = core.i32.add.checked(left: v, right: v)
  when ok fail Bad
  r: i32 = core.i32.add.checked(left: tmp, right: tmp)
  return r
}
graph main {
  call__tmp: i32 = const 1
  flag: bool = const false
  call: i32 = g(ok: flag, v: call__tmp) handle {
    Bad => 99
  }
  out result = call
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 4})

    def test_handle_helpers_do_not_become_default_graph(self):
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
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 5})
        self.assertEqual(mod["graphs"][0]["name"], "main")
        self.assertTrue(all(not g["name"].startswith("__handle") for g in mod["graphs"][:1]))

    def test_two_graphs_same_handle_node_name_do_not_collide(self):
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
graph first {
  x: i32 = const 10
  y: i32 = const 2
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 1
  }
  out result = v
}
graph second {
  x: i32 = const 20
  y: i32 = const 4
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 2
  }
  out result = v
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "first", {}, {}), {"result": 5})
        self.assertEqual(execute_module(mod, "second", {}, {}), {"result": 5})
        names = [g["name"] for g in mod["graphs"]]
        self.assertEqual(len(names), len(set(names)))

    def test_unreachable_handle_arm_rejected(self):
        src = """
module m
enum MathErr {
  DivByZero
  Bad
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
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
    Bad => 77
  }
  out result = v
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("never run", str(ctx.exception))

    def test_wrong_declared_result_type_rejected(self):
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
  v: bool = safe_div(a: x, b: y) handle {
    DivByZero => true
  }
  out result = v
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("returns i32, not bool", str(ctx.exception))

    def test_wrong_argument_type_rejected(self):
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
  x: bool = const true
  y: i32 = const 2
  v: i32 = safe_div(a: x, b: y) handle {
    DivByZero => 99
  }
  out result = v
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("argument", str(ctx.exception).lower())

    def test_old_program_byte_identical(self):
        # baseline generated from main (origin/main) for this exact source
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        expected = {"format": "nova.graph/0.1", "graphs": [{"name": "main", "nodes": [{"attributes": {"value": 1}, "id": "a", "inputs": {}, "op": "core.const", "outputs": {"value": "i32"}, "version": 1}], "outputs": {"result": "a.value"}}], "module": "m"}
        self.assertEqual(parse_text(src), expected)

if __name__ == "__main__":
    unittest.main()
