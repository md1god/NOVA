import json
import unittest
from pathlib import Path

from nova.core import NovaError, execute_module, load_module
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent


class NovaTextTests(unittest.TestCase):
    def test_add_example_matches_json_example(self):
        text_module = load_module(ROOT / "examples" / "add.nova")
        self.assertEqual(execute_module(text_module), {"answer": 42})
        json_module = json.loads((ROOT / "examples" / "add.json").read_text(encoding="utf-8"))
        self.assertEqual(execute_module(text_module), execute_module(json_module))

    def test_bool_select_and_comparison(self):
        module = parse_text("""
module m
graph g {
  a: i32 = const -5   # negative
  b: i32 = const 7
  lt: bool = core.i32.lt(left: a, right: b)
  pick: i32 = core.bool.select(condition: lt, if_true: a, if_false: b)
  out r = pick
  out flag = lt.value
}
""")
        self.assertEqual(execute_module(module), {"r": -5, "flag": True})

    def test_overflow_still_checked(self):
        module = parse_text("""
graph g {
  a: i32 = const 2147483647
  b: i32 = const 1
  s: i32 = core.i32.add.checked(left: a, right: b)
  out r = s
}
""")
        with self.assertRaises(NovaError):
            execute_module(module)

    def test_racing_sketch_is_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            load_module(ROOT / "examples" / "racing.nova")
        self.assertIn("line", str(ctx.exception))

    def test_diagnostics_include_line_numbers(self):
        cases = {
            "graph g {\n  x = 3\n}": "line 2",
            "graph g {\n  a: i32 = const 0x10\n}": "line 2",
            "graph g {\n  a: i32 = const 1\n  a2: i32 = core.i32.eq(left a, right: a)\n}": "line 3",
            "module a\nmodule b\ngraph g {\n}": "line 2",
            "graph g {\n}\n}": "line 3",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                with self.assertRaises(NovaError) as ctx:
                    parse_text(source)
                self.assertIn(expected, str(ctx.exception))

    def test_structural_errors(self):
        for source in ("", "module m", "graph g {\n  a: i32 = const 1"):
            with self.subTest(source=source):
                with self.assertRaises(NovaError):
                    parse_text(source)

    def test_duplicate_argument_and_output(self):
        with self.assertRaises(NovaError):
            parse_text("graph g {\n  a: i32 = core.i32.eq(left: a, left: a)\n}")
        with self.assertRaises(NovaError):
            parse_text("graph g {\n  a: i32 = const 1\n  out r = a\n  out r = a\n}")

    def test_semantic_checks_still_run_on_parsed_text(self):
        module = parse_text("graph g {\n  a: bool = const 1\n  out r = a\n}")
        with self.assertRaises(NovaError):
            execute_module(module)
        module = parse_text("graph g {\n  a: i32 = core.unknown.op(x: a)\n}")
        with self.assertRaises(NovaError):
            execute_module(module)

    def test_cycle_in_text_is_rejected(self):
        module = parse_text("""
graph g {
  a: i32 = core.i32.add.checked(left: b, right: b)
  b: i32 = core.i32.add.checked(left: a, right: a)
  out r = a
}
""")
        with self.assertRaises(NovaError):
            execute_module(module)


if __name__ == "__main__":
    unittest.main()
