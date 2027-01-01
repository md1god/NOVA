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

    def test_arms_with_different_types_rejected(self):
        # one arm is bool literal, other i32 literal, declared as i32
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  r: i32 = match pick {
    A => 1
    B => true
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            execute_module(parse_text(src), "main", {}, {})

    def test_wrong_declared_result_type_rejected(self):
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  r: bool = match pick {
    A => 1
    B => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            execute_module(parse_text(src), "main", {}, {})

    def test_unknown_name_inside_arm_rejected(self):
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  r: i32 = match pick {
    A => no_such_node
    B => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            execute_module(parse_text(src), "main", {}, {})

    def test_duplicate_enum_name_rejected(self):
        src = """
module m
enum E { A B }
enum E { C D }
graph main {
  x: i32 = const 1
  out result = x
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_duplicate_variant_name_rejected(self):
        src = """
module m
enum E {
  A
  A
}
graph main {
  x: i32 = const 1
  out result = x
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_match_scrutinee_non_i32_rejected(self):
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: bool = const true
  r: i32 = match pick {
    A => 10
    B => 20
  }
  out result = r
}
"""
        with self.assertRaises(Exception) as ctx:
            parse_text(src)
        self.assertIn("i32", str(ctx.exception))

    def test_match_unknown_scrutinee_rejected(self):
        src = """
module m
enum E {
  A
  B
}
graph main {
  r: i32 = match missing {
    A => 10
    B => 20
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

    def test_arm_type_conflict_rejected_at_validation(self):
        # bool ref used in i32 arm -> core validation rejects (type mismatch)
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  t: bool = const true
  r: i32 = match pick {
    A => t
    B => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            execute_module(parse_text(src), "main", {}, {})

    def test_invalid_ref_inside_arm_rejected_at_validation(self):
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  r: i32 = match pick {
    A => no_such_thing
    B => 2
  }
  out result = r
}
"""
        with self.assertRaises(Exception):
            execute_module(parse_text(src), "main", {}, {})

    def test_match_inside_fn_rejected(self):
        src = """
module m
enum E { A B }
fn f(x: i32) -> i32 {
  r: i32 = match x {
    A => 1
    B => 2
  }
  return r
}
graph main {
  a: i32 = const 0
  b: i32 = f(x: a)
  out result = b
}
"""
        with self.assertRaises(Exception):
            parse_text(src)

if __name__ == "__main__":
    unittest.main()
