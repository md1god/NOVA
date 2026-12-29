import unittest
from pathlib import Path

from nova.core import NovaError, execute_module, load_module, validate_module
from nova.text import (
    MAX_EXPANDED_LINES,
    MAX_LITERAL_DEPTH,
    MAX_LITERAL_ELEMENTS,
    MAX_NODE_ARGUMENTS,
    MAX_REPEAT_DEPTH,
    MAX_REPEAT_WORK_UNITS,
    MAX_SOURCE_LINES,
    MAX_TEXT_SOURCE_BYTES,
    parse_text,
)

ROOT = Path(__file__).resolve().parent.parent


class NovaTextGrammarReferenceTests(unittest.TestCase):
    def test_documented_limits_match_parser(self):
        # These limits are documented in docs/NOVA-LANGUAGE.md.
        self.assertEqual(MAX_TEXT_SOURCE_BYTES, 64 * 1024 * 1024)
        self.assertEqual(MAX_SOURCE_LINES, 250000)
        self.assertEqual(MAX_EXPANDED_LINES, 250000)
        self.assertEqual(MAX_LITERAL_ELEMENTS, 1000000)
        self.assertEqual(MAX_LITERAL_DEPTH, 16)
        self.assertEqual(MAX_NODE_ARGUMENTS, 64)
        self.assertEqual(MAX_REPEAT_WORK_UNITS, 1000000)
        self.assertEqual(MAX_REPEAT_DEPTH, 4)

    def test_grammar_constructs_lower_to_documented_shape(self):
        module = parse_text(
            """
module demo
graph main {
  capability log: Trace.Write
  input x: i32
  one: i32 = const 1
  sum: i32 = core.i32.add.checked(left: x, right: one)
  traced: i32 = core.i32.trace(value: sum) using log
  ok: bool = core.i32.lt(left: x, right: sum)
  require ok
  ensure ok
  adjusted_only
  out answer = traced
  out flag = ok.value
}
"""
        )
        self.assertEqual(module["format"], "nova.graph/0.1")
        self.assertEqual(module["module"], "demo")
        graph = module["graphs"][0]
        self.assertEqual(graph["name"], "main")
        self.assertEqual(graph["capabilities"], {"log": "Trace.Write"})
        self.assertEqual(graph["requires"], ["ok"])
        self.assertEqual(graph["ensures"], ["ok"])
        self.assertTrue(graph["adjusted_only"])
        self.assertEqual(graph["outputs"], {"answer": "traced.value", "flag": "ok.value"})

        nodes = {node["id"]: node for node in graph["nodes"]}
        self.assertEqual(nodes["x"]["op"], "core.input")
        self.assertEqual(nodes["x"]["outputs"]["value"], "i32")
        self.assertEqual(nodes["one"]["op"], "core.const")
        self.assertEqual(nodes["one"]["attributes"]["value"], 1)
        self.assertEqual(nodes["sum"]["inputs"], {"left": "x.value", "right": "one.value"})
        self.assertEqual(nodes["traced"]["capability"], "log")
        self.assertEqual(nodes["traced"]["version"], 1)

    def test_repeat_unrolling_is_parse_time_and_half_open(self):
        module = parse_text(
            """
graph g {
  repeat i in 0..3 {
    n{i}: i32 = const {i}
  }
  out first = n0
  out last = n2
}
"""
        )
        ids = [node["id"] for node in module["graphs"][0]["nodes"]]
        self.assertEqual(ids, ["n0", "n1", "n2"])
        self.assertEqual(execute_module(module), {"first": 0, "last": 2})

    def test_loop_and_region_attributes_are_parsed(self):
        loop_mod = parse_text(
            """
graph step {
  input n: i64
  input steps: i64
  one: i64 = const 1
  go: bool = core.i64.gt(left: n, right: one)
  n1: i64 = core.i64.add.checked(left: n, right: one)
  s1: i64 = core.i64.add.checked(left: steps, right: one)
  out continue = go
  out next_n = n1
  out next_steps = s1
}
graph main {
  input start: i64
  zero: i64 = const 0
  r: i64 = core.loop.fold(n: start, steps: zero, @body: step, @max_iters: 10, @result: steps)
  out steps = r
}
"""
        )
        loop_node = [n for n in loop_mod["graphs"][1]["nodes"] if n["id"] == "r"][0]
        self.assertEqual(loop_node["op"], "core.loop.fold")
        self.assertEqual(loop_node["attributes"], {"body": "step", "max_iters": 10, "result": "steps"})
        self.assertEqual(loop_node["inputs"], {"n": "start.value", "steps": "zero.value"})

        region_mod = parse_text(
            """
graph then_g {
  input amount: i64
  one: i64 = const 1
  v: i64 = core.i64.add.checked(left: amount, right: one)
  out value = v
}
graph else_g {
  input amount: i64
  one: i64 = const 1
  v: i64 = core.i64.sub.checked(left: amount, right: one)
  out value = v
}
graph main {
  input cond: bool
  input amount: i64
  r: i64 = core.region.if(condition: cond, amount: amount, @then: then_g, @else: else_g)
  out value = r
}
"""
        )
        region_node = [n for n in region_mod["graphs"][2]["nodes"] if n["id"] == "r"][0]
        self.assertEqual(region_node["attributes"], {"then": "then_g", "else": "else_g"})
        self.assertEqual(region_node["inputs"], {"condition": "cond.value", "amount": "amount.value"})

    def test_comments_and_strings_follow_lexical_rules(self):
        module = parse_text(
            """
graph g {
  s: str = const "hash # not a comment"
  out s = s
}
"""
        )
        self.assertEqual(execute_module(module), {"s": "hash # not a comment"})

        with self.assertRaisesRegex(NovaError, "invalid string literal"):
            parse_text('graph g {\n  s: str = const "unterminated\n}\n')

    def test_invalid_syntax_cases_are_rejected(self):
        cases = [
            ("", "at least one graph"),
            ("module m\nmodule n\ngraph g { }", "'module' must appear once"),
            ("graph g {\n  x = 3\n}", "unrecognized statement"),
            ("graph g {\n  a: i32 = const 1\n  a: i32 = const 2\n}\n", None),  # parser accepts dup node ids; validator rejects
            ("graph g {\n  a: i32 = const 1\n  out r = a\n  out r = a\n}\n", "duplicate output"),
            ("graph g {\n  capability log: Trace.Write\n  capability log: Trace.Write\n}\n", "duplicate capability"),
            ("graph g {\n  adjusted_only\n  adjusted_only\n}\n", "duplicate adjusted_only"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                if source == "graph g {\n  a: i32 = const 1\n  a: i32 = const 2\n}\n":
                    mod = parse_text(source)
                    with self.assertRaises(NovaError):
                        validate_module(mod)
                else:
                    with self.assertRaises(NovaError) as ctx:
                        parse_text(source)
                    if message:
                        self.assertIn(message, str(ctx.exception))

    def test_reference_examples_parse_and_validate(self):
        examples = [
            "examples/add.nova",
            "examples/inputs.nova",
            "examples/trace.nova",
            "examples/conditional_region.nova",
            "examples/collatz_loop.nova",
            "examples/gauss_sum_identity.nova",
            "examples/euler_primes.nova",
            "examples/permutation-test.nova",
        ]
        for rel in examples:
            with self.subTest(example=rel):
                module = load_module(ROOT / rel)
                self.assertEqual(module.get("format"), "nova.graph/0.1")
                self.assertTrue(module.get("graphs"))