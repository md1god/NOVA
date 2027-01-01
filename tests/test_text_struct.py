from pathlib import Path
import json
import unittest

from nova.text import parse_text
from nova.core import execute_module, validate_module


ROOT = Path(__file__).resolve().parents[1]


class TextStructTests(unittest.TestCase):
    def test_struct_lowers_and_runs(self):
        src = (ROOT / "examples/struct_point.nova").read_text(encoding="utf-8")
        mod = parse_text(src)
        # Structs are parser aliases, not Core operations or runtime values.
        ops = [node["op"] for node in mod["graphs"][0]["nodes"]]
        self.assertNotIn("Point", ops)
        self.assertEqual(execute_module(mod, "main", {}, {})["result"], 5)

    def test_missing_field_rejected(self):
        src = """module m
struct P {
  x: i32
  y: i32
}
graph main {
  a: i32 = const 1
  p: P = P(x: a)
  out result = a
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_duplicate_field_rejected(self):
        src = """module m
struct P {
  x: i32
  x: i32
}
graph main {
  a: i32 = const 1
  out result = a
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_field_type_mismatch_rejected_at_construction(self):
        src = """module m
struct P {
  x: i32
}
graph main {
  a: f64 = const 1.0
  p: P = P(x: a)
  out result = a
}
"""
        with self.assertRaisesRegex(Exception, "expects i32, got f64"):
            parse_text(src)

    def test_struct_field_can_be_a_graph_output(self):
        src = """module m
struct P {
  x: i32
}
graph main {
  a: i32 = const 7
  p: P = P(x: a)
  out result = p.x
}
"""
        self.assertEqual(execute_module(parse_text(src), "main", {}, {})["result"], 7)

    def test_struct_bool_field_can_be_a_contract(self):
        src = """module m
struct Gate {
  ok: bool
}
graph main {
  flag: bool = const true
  gate: Gate = Gate(ok: flag)
  require gate.ok
  out result = flag
}
"""
        module = parse_text(src)
        self.assertEqual(module["graphs"][0]["requires"], ["flag"])
        self.assertIs(execute_module(module, "main", {}, {})["result"], True)

    def test_old_program_lowers_to_golden_core_graph(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        expected = {
            "format": "nova.graph/0.1",
            "module": "m",
            "graphs": [{
                "name": "main",
                "nodes": [{
                    "id": "a",
                    "op": "core.const",
                    "version": 1,
                    "inputs": {},
                    "outputs": {"value": "i32"},
                    "attributes": {"value": 1},
                }],
                "outputs": {"result": "a.value"},
            }],
        }
        self.assertEqual(parse_text(src), expected)


if __name__ == "__main__":
    unittest.main()
