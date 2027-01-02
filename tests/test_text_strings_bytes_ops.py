import unittest

from nova.core import execute_module
from nova.errors import NovaError
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


def run(src, graph="main", inputs=None):
    mod = parse_text(src)
    return execute_module(mod, graph, {}, inputs or {}), execute_module_compiled(mod, graph, {}, inputs or {})


class TextStringsBytesOpsTests(unittest.TestCase):
    def test_str_len_get_slice_concat(self):
        src = '''
module m
graph main {
  a: str = const "é😀"
  x: str = const "x"
  one: i32 = const 1
  two: i32 = const 2
  n: i32 = core.str.len(value: a)
  c: i32 = core.str.get(value: a, index: one)
  s: str = core.str.slice(value: a, start: one, end: two)
  j: str = core.str.concat(left: x, right: a)
  out n = n
  out c = c
  out s = s
  out j = j
}
'''
        want = {"n": 2, "c": 128512, "s": "😀", "j": "xé😀"}
        i, c = run(src)
        self.assertEqual(i, want)
        self.assertEqual(c, want)

    def test_str_from_i32_and_parse_i32(self):
        src = '''
module m
graph main {
  neg: i32 = const -42
  s: str = const "123"
  f: str = core.str.from_i32(value: neg)
  p: i32 = core.str.parse_i32(value: s)
  out f = f
  out p = p
}
'''
        want = {"f": "-42", "p": 123}
        i, c = run(src)
        self.assertEqual(i, want); self.assertEqual(c, want)

    def test_str_bytes_roundtrip_utf8(self):
        src = '''
module m
graph main {
  s: str = const "héllo€"
  b: bytes = core.bytes.from_str(value: s)
  s2: str = core.str.from_bytes(value: b)
  n: i32 = core.bytes.len(value: b)
  out s2 = s2
  out n = n
}
'''
        i, c = run(src)
        self.assertEqual(i["s2"], "héllo€")
        self.assertEqual(c["s2"], "héllo€")
        self.assertEqual(i["n"], 9)  # h(1) é(2) l(1) l(1) o(1) €(3)
        self.assertEqual(c["n"], 9)

    def test_str_slice_empty_and_full(self):
        src = '''
module m
graph main {
  s: str = const "abc"
  z: i32 = const 0
  three: i32 = const 3
  e: str = core.str.slice(value: s, start: z, end: z)
  all: str = core.str.slice(value: s, start: z, end: three)
  out e = e
  out all = all
}
'''
        i, c = run(src)
        self.assertEqual(i, {"e": "", "all": "abc"})
        self.assertEqual(c, {"e": "", "all": "abc"})

    def test_str_get_out_of_range_rejected(self):
        src = '''
module m
graph main {
  s: str = const "ab"
  idx: i32 = const 2
  c: i32 = core.str.get(value: s, index: idx)
  out c = c
}
'''
        mod = parse_text(src)
        for ex in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                ex(mod)

    def test_str_slice_invalid_bounds_rejected(self):
        src = '''
module m
graph main {
  s: str = const "ab"
  one: i32 = const 1
  zero: i32 = const 0
  bad: str = core.str.slice(value: s, start: one, end: zero)
  out bad = bad
}
'''
        mod = parse_text(src)
        for ex in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                ex(mod)

    def test_str_slice_respects_max_array_length(self):
        src = '''
module m
graph main {
  s: str = const "abc"
  one: i32 = const 1
  three: i32 = const 3
  r: str = core.str.slice(value: s, start: one, end: three)
  out r = r
}
'''
        mod = parse_text(src)
        from nova.core import Limits
        for ex in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                ex(mod, limits=Limits(max_array_length=1))
            self.assertEqual(ctx.exception.code, "nova.resource.cell_budget_exceeded")
            self.assertIn("exceeds the limit of 1", str(ctx.exception))

    def test_str_parse_invalid_rejected(self):
        bad = ["", "01", "-0", "+1", "12x", " 1", "1 ", "2147483648", "-2147483649"]
        for lit in bad:
            src = f'''
module m
graph main {{
  s: str = const {__import__('json').dumps(lit)}
  n: i32 = core.str.parse_i32(value: s)
  out n = n
}}
'''
            mod = parse_text(src)
            for ex in (execute_module, execute_module_compiled):
                with self.assertRaises(NovaError, msg=lit):
                    ex(mod)

    def test_str_from_bytes_invalid_utf8_rejected(self):
        src = '''
module m
graph main {
  b: bytes = const [255, 254]
  s: str = core.str.from_bytes(value: b)
  out s = s
}
'''
        mod = parse_text(src)
        for ex in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                ex(mod)

    def test_bytes_from_str_too_large_rejected(self):
        # max_array_length default is 1_000_000; use a small limit via execute_module directly
        from nova.core import Limits
        src = '''
module m
graph main {
  s: str = const "abcd"
  b: bytes = core.bytes.from_str(value: s)
  out b = b
}
'''
        mod = parse_text(src)
        with self.assertRaises(NovaError):
            execute_module(mod, limits=Limits(max_array_length=3))

    def test_str_concat_too_large_rejected(self):
        from nova.core import Limits
        src = '''
module m
graph main {
  a: str = const "ab"
  b: str = const "cd"
  c: str = core.str.concat(left: a, right: b)
  out c = c
}
'''
        mod = parse_text(src)
        with self.assertRaises(NovaError):
            execute_module(mod, limits=Limits(max_array_length=3))

    def test_str_len_i32_overflow_rejected(self):
        # construct a big string via concat in a loop-like way? easier direct core call
        from nova.core import Limits
        from nova import strings as strings_mod
        with self.assertRaises(NovaError):
            strings_mod.evaluate("core.str.len", ["a" * (2**31)], "t", 2**31)

    def test_existing_str_ops_still_work(self):
        src = '''
module m
graph main {
  a: str = const "مرحبا"
  b: str = const "مرحبا"
  eq: bool = core.str.eq(left: a, right: b)
  n: str = core.str.normalize_arabic.arabic_1(value: a)
  out eq = eq
  out n = n
}
'''
        i, c = run(src)
        self.assertTrue(i["eq"])
        self.assertTrue(c["eq"])
        self.assertIsInstance(i["n"], str)


if __name__ == "__main__":
    unittest.main()
