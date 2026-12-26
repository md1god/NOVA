import json
import unittest
from unittest import mock
from pathlib import Path

from nova.core import NovaError, execute_module, load_module
from nova.text import MAX_LITERAL_ELEMENTS, MAX_NODE_ARGUMENTS, MAX_SOURCE_LINES, parse_text
from nova import text as text_module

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
            load_module(ROOT / "sketches" / "racing.nova")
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

    def test_duplicate_loop_fold_attributes_are_rejected(self):
        base = "@body: step, @max_iters: 10, @result: n"
        duplicates = (
            base + ", @body: other",
            base + ", @max_iters: 11",
            base + ", @result: other",
        )
        for args in duplicates:
            source = (
                "module m\ngraph main {\n"
                f"  loop: i32 = core.loop.fold({args}, n: seed)\n"
                "  out result = loop\n"
                "}\n"
            )
            with self.subTest(args=args):
                with self.assertRaisesRegex(NovaError, "duplicate loop attribute"):
                    parse_text(source)

    def test_oversized_loop_max_iters_literal_is_a_nova_error(self):
        too_many_digits = "9" * 5000
        source = (
            "graph main {\n"
            f"  loop: i32 = core.loop.fold(@body: body, @max_iters: {too_many_digits}, "
            "@result: n, n: seed)\n"
            "}\n"
        )
        with self.assertRaisesRegex(NovaError, r"line 2:.*max_iters"):
            parse_text(source)

    def test_array_literal_element_limit_is_checked_before_split(self):
        values = ",".join("0" for _ in range(MAX_LITERAL_ELEMENTS + 1))
        source = (
            "graph g {\n"
            f"  values: f64[] = const [{values}]\n"
            "}\n"
        )
        with self.assertRaisesRegex(NovaError, "array literal exceeds"):
            parse_text(source)

    def test_nested_array_literal_is_rejected_without_recursion(self):
        with self.assertRaisesRegex(NovaError, "nested array literals"):
            parse_text("graph g {\n  values: f64[] = const [[1], [2]]\n}\n")

    def test_node_argument_count_is_bounded_before_split(self):
        arguments = ", ".join(f"arg{i}: value" for i in range(MAX_NODE_ARGUMENTS + 1))
        source = (
            "graph g {\n"
            f"  result: i32 = core.i32.add.checked({arguments})\n"
            "}\n"
        )
        with self.assertRaisesRegex(NovaError, "more than 64 arguments"):
            parse_text(source)

    def test_utf8_byte_count_does_not_allocate_an_encoded_copy(self):
        with mock.patch.object(text_module, "MAX_TEXT_SOURCE_BYTES", 4):
            self.assertTrue(text_module._utf8_within_limit("éé", 4))
            self.assertFalse(text_module._utf8_within_limit("ééa", 4))
            self.assertIsNone(text_module._utf8_within_limit("\\ud800", 4))
            with self.assertRaisesRegex(NovaError, "valid Unicode scalar"):
                parse_text("\\ud800")

    def test_physical_source_line_count_uses_splitlines_semantics(self):
        source = "graph empty {\n" + "\n" * (MAX_SOURCE_LINES - 2) + "}\n"
        self.assertEqual(len(source.splitlines()), MAX_SOURCE_LINES)
        parse_text(source)  # a final line break does not create a phantom extra line
        with self.assertRaisesRegex(NovaError, "physical lines"):
            parse_text(source + "\n")
        too_many_lines = "x\n" * MAX_SOURCE_LINES + "x"
        with self.assertRaisesRegex(NovaError, "physical lines"):
            parse_text(too_many_lines)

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


class RepeatTests(unittest.TestCase):
    def run_src(self, src):
        from nova.core import execute_module
        return execute_module(parse_text(src))

    def wrap(self, body):
        return "module t\ngraph main {\n  s0: i32 = const 0\n" + body + "\n  out total = s3\n}\n"

    def test_unrolls_with_offsets(self):
        body = ("  repeat i in 1..4 {\n    c{i}: i32 = const {i}\n"
                "    s{i}: i32 = core.i32.add.checked(left: s{i-1}, right: c{i})\n  }")
        self.assertEqual(self.run_src(self.wrap(body)), {"total": 6})

    def test_nested_and_empty_ranges(self):
        body = ("  repeat i in 3..3 {\n    nope{i}: i32 = const 1\n  }\n"
                "  c1: i32 = const 1\n  c2: i32 = const 2\n  c3: i32 = const 3\n"
                "  s1: i32 = core.i32.add.checked(left: s0, right: c1)\n"
                "  s2: i32 = core.i32.add.checked(left: s1, right: c2)\n"
                "  s3: i32 = core.i32.add.checked(left: s2, right: c3)")
        self.assertEqual(self.run_src(self.wrap(body)), {"total": 6})

    def test_errors_report_original_line(self):
        src = "module t\ngraph main {\n  repeat i in 0..2 {\n    x{j}: i32 = const 1\n  }\n}\n"
        with self.assertRaisesRegex(NovaError, "line 4.*unknown repeat variable"):
            parse_text(src)

    def test_rejects_misuse(self):
        bad = [
            "module t\nrepeat i in 0..2 {\n}\n",                                   # outside a graph
            "module t\ngraph main {\n  repeat i in 0..2 {\n    x: i32 = const 1\n",  # unclosed
            "module t\ngraph main {\n  repeat i in 0..2 {\n    repeat i in 0..2 {\n    }\n  }\n}\n",  # shadow
            "module t\ngraph main {\n  repeat i in 0..1000000 {\n    x{i}: i32 = const 1\n  }\n}\n",
            "module t\ngraph main {\n  repeat a in 0..2 {\n repeat b in 0..2 {\n repeat c in 0..2 {\n"
            " repeat d in 0..2 {\n repeat e in 0..2 {\n x{a}{b}{c}{d}{e}: i32 = const 1\n"
            " }\n }\n }\n }\n }\n}\n",                                              # too deep
        ]
        for src in bad:
            with self.assertRaises(NovaError, msg=src):
                parse_text(src)

    def test_empty_nested_repeat_work_is_bounded(self):
        src = ("module t\ngraph main {\n"
               " repeat a in 0..2000 {\n"
               "  repeat b in 0..2000 {\n"
               "  }\n"
               " }\n"
               "}\n")
        with self.assertRaisesRegex(NovaError, "repeat expansion exceeds"):
            parse_text(src)

    def test_zero_range_repeat_blocks_inside_outer_loop_are_counted(self):
        empty_blocks = "".join(
            f"  repeat empty_{index} in 0..0 {{\n  }}\n"
            for index in range(1001)
        )
        src = "module t\ngraph main {\n repeat outer in 0..1000 {\n" + empty_blocks + " }\n}\n"
        with self.assertRaisesRegex(NovaError, "repeat expansion exceeds"):
            parse_text(src)

    def test_repeated_empty_block_scanning_is_bounded(self):
        hidden_body = "    ignored\n" * 600
        src = ("module t\ngraph main {\n"
               " repeat outer in 0..2000 {\n"
               "  repeat empty in 0..0 {\n" + hidden_body +
               "  }\n }\n}\n")
        with self.assertRaisesRegex(NovaError, "repeat expansion exceeds"):
            parse_text(src)

    def test_expansion_bomb_is_bounded(self):
        src = ("module t\ngraph main {\n repeat a in 0..600 {\n  repeat b in 0..600 {\n"
               "   x{a}_{b}: i32 = const 1\n  }\n }\n}\n")
        with self.assertRaisesRegex(NovaError, "program expands to more than 250000 lines"):
            parse_text(src)
