import unittest

from nova.core import execute_module
from nova.errors import ErrorCode, NovaError
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

SCAN_BYTES = """module byte_scan
graph body {
  input i: i32
  input data: bytes
  one: i32 = const 1
  length: i32 = core.bytes.len(value: data)
  cont: bool = core.i32.lt(left: i, right: length)
  next_i: i32 = core.i32.add.checked(left: i, right: one)
  out continue = cont
  out next_i = next_i
}
graph main {
  input data: bytes
  zero: i32 = const 0
  count: i32 = core.loop.fold(i: zero, data: data, @body: body, @max_iters: 100, @result: i)
  out count = count
}
"""


class TextRuntimeLoopTests(unittest.TestCase):
    def test_bytes_state_loop_scans_runtime_bytes(self):
        module = parse_text(SCAN_BYTES)
        inputs = {"data": list(b"hello")}
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, inputs), {"count": 5})

    def test_bytes_state_loop_can_derive_value_from_each_byte(self):
        src = """module byte_sum
graph body {
  input i: i32
  input data: bytes
  input total: i32
  zero: i32 = const 0
  one: i32 = const 1
  length: i32 = core.bytes.len(value: data)
  cont: bool = core.i32.lt(left: i, right: length)
  safe_i: i32 = core.bool.select(condition: cont, if_true: i, if_false: zero)
  byte: i32 = core.bytes.get(value: data, index: safe_i)
  addend: i32 = core.bool.select(condition: cont, if_true: byte, if_false: zero)
  next_total: i32 = core.i32.add.checked(left: total, right: addend)
  next_i: i32 = core.i32.add.checked(left: i, right: one)
  out continue = cont
  out next_i = next_i
  out next_total = next_total
}
graph main {
  input data: bytes
  zero: i32 = const 0
  total: i32 = core.loop.fold(i: zero, data: data, total: zero, @body: body, @max_iters: 100, @result: total)
  out total = total
}
"""
        module = parse_text(src)
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, {"data": [65, 66, 67]}), {"total": 198})

    def test_text_state_loop_counts_code_points(self):
        src = """module text_len
graph body {
  input s: str
  input done: bool
  stop: bool = const false
  out continue = stop
  out next_done = stop
}
graph main {
  s: str = const "abc"
  flag: bool = const false
  done: str = core.loop.fold(s: s, done: flag, @body: body, @max_iters: 2, @result: s)
  out keep = s
  out done = done
}
"""
        module = parse_text(src)
        for execute in (execute_module, execute_module_compiled):
            self.assertEqual(execute(module, "main", {}, {}), {"keep": "abc", "done": "abc"})

    def test_bytes_loop_iteration_limit_is_error_not_truncation(self):
        module = parse_text(SCAN_BYTES.replace("@max_iters: 100", "@max_iters: 3"))
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                execute(module, "main", {}, {"data": list(b"hello")})
            self.assertEqual(ctx.exception.code, ErrorCode.ITERATION_LIMIT_EXCEEDED)

    def test_bytes_loop_still_rejects_array_state(self):
        src = """module bad
graph body {
  input xs: f64[]
  stop: bool = const false
  out continue = stop
}
graph main {
  xs: f64[] = const [1.0]
  r: f64[] = core.loop.fold(xs: xs, @body: body, @max_iters: 1, @result: xs)
  out r = r
}
"""
        module = parse_text(src)
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "scalar"):
                execute(module)

    def test_bytes_loop_body_must_declare_continue(self):
        src = """module missing_continue
graph body {
  input data: bytes
  out next_data = data
}
graph main {
  data: bytes = const [1]
  r: bytes = core.loop.fold(data: data, @body: body, @max_iters: 1, @result: data)
  out r = r
}
"""
        module = parse_text(src)
        with self.assertRaisesRegex(NovaError, "output continue"):
            execute_module(module)

    def test_bytes_loop_body_cannot_declare_capability(self):
        src = """module cap
graph body {
  input data: bytes
  capability c: Trace.Write
  stop: bool = const false
  out continue = stop
}
graph main {
  data: bytes = const [1]
  r: bytes = core.loop.fold(data: data, @body: body, @max_iters: 1, @result: data)
  out r = r
}
"""
        module = parse_text(src)
        with self.assertRaisesRegex(NovaError, "capabilities"):
            execute_module(module)

    def test_nested_bytes_loop_rejected(self):
        src = """module nested
graph inner {
  input data: bytes
  stop: bool = const false
  out continue = stop
}
graph body {
  input data: bytes
  r: bytes = core.loop.fold(data: data, @body: inner, @max_iters: 1, @result: data)
  stop: bool = const false
  out continue = stop
}
graph main {
  data: bytes = const [1]
  r: bytes = core.loop.fold(data: data, @body: body, @max_iters: 1, @result: data)
  out r = r
}
"""
        module = parse_text(src)
        with self.assertRaisesRegex(NovaError, "nested"):
            execute_module(module)


if __name__ == "__main__":
    unittest.main()
