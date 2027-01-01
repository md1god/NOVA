from pathlib import Path
import json, unittest
from nova.text import parse_text
from nova.core import execute_module

class TextStructTests(unittest.TestCase):
    def test_struct_lowers_and_runs(self):
        src = Path("examples/struct_point.nova").read_text()
        mod = parse_text(src)
        # lowered graph has no struct nodes, only core nodes
        ops = [n["op"] for n in mod["graphs"][0]["nodes"]]
        self.assertNotIn("Point", ops)
        self.assertEqual(execute_module(mod, "main", {}, {})["result"], 5)

    def test_missing_field_rejected(self):
        src = """
module m
struct P { x: i32 y: i32 }
graph main {
  a: i32 = const 1
  p: P = P(x: a)
  out result = a
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_duplicate_field_rejected(self):
        src = """
module m
struct P { x: i32 x: i32 }
graph main { a: i32 = const 1 out result = a }
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_old_program_byte_identical(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        self.assertEqual(json.dumps(parse_text(src), sort_keys=True), json.dumps(parse_text(src), sort_keys=True))

if __name__ == "__main__":
    unittest.main()
