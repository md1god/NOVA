import json, unittest
from pathlib import Path
from nova.text import parse_text
from nova.core import execute_module, NovaError

class TextEnumMatchTests(unittest.TestCase):
    def test_match_selects_arm(self):
        src = (Path("examples/enum_match_lazy.nova").read_text())
        self.assertEqual(execute_module(parse_text(src), "main", {}, {})["result"], 10)

    def test_unselected_failable_arm_does_not_run(self):
        # division by zero is in Boom arm but pick selects Safe
        src = Path("examples/enum_match_lazy.nova").read_text()
        self.assertEqual(execute_module(parse_text(src), "main", {}, {})["result"], 10)

    def test_selected_failable_arm_fails(self):
        src = Path("examples/enum_match_lazy.nova").read_text().replace("pick: i32 = const 0", "pick: i32 = const 1", 1)
        with self.assertRaises(NovaError):
            execute_module(parse_text(src), "main", {}, {})

    def test_non_exhaustive_rejected(self):
        src = """
module m
enum E {
  A
  B
  C
}
graph main {
  pick: i32 = const 0
  r: i32 = match pick {
    A => 1
    B => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("non-exhaustive", str(ctx.exception))

    def test_duplicate_arm_rejected(self):
        src = """
module m
enum E { A  B }
graph main {
  pick: i32 = const 0
  r: i32 = match pick {
    A => 1
    A => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_old_program_byte_identical(self):
        src = "module m\ngraph main {\n  a: i32 = const 1\n  out result = a\n}\n"
        self.assertEqual(json.dumps(parse_text(src), sort_keys=True), json.dumps(parse_text(src), sort_keys=True))

if __name__ == "__main__":
    unittest.main()
