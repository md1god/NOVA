import json, unittest
from pathlib import Path
from nova.pybackend import execute_module_compiled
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
        expected = (
            '{"format": "nova.graph/0.1", "graphs": [{"name": "main", "nodes": [{"attributes": {"value": 1}, '
            '"id": "a", "inputs": {}, "op": "core.const", "outputs": {"value": "i32"}, "version": 1}], '
            '"outputs": {"result": "a.value"}}], "module": "m"}'
        )
        self.assertEqual(json.dumps(parse_text(src), sort_keys=True), expected)

    def test_tag_outside_the_enum_is_rejected(self):
        for variants in (("X",), ("X", "Y", "Z")):
            arms = "".join(f" {v} => {n}\n" for n, v in enumerate(variants, 1))
            body = "".join(f" {v}\n" for v in variants)
            module = parse_text(
                "enum E {\n" + body + "}\ngraph main {\n input p: i32\n r: i32 = match p {\n"
                + arms + " }\n out o = r\n}\n"
            )
            for tag in range(len(variants)):
                self.assertEqual(execute_module(module, inputs={"p": tag}), {"o": tag + 1})
            for tag in (-1, len(variants), 99):
                with self.assertRaises(NovaError):
                    execute_module(module, inputs={"p": tag})
                with self.assertRaises(NovaError):
                    execute_module_compiled(module, inputs={"p": tag})

    def test_enum_variant_declaration_requires_i32_type(self):
        # Enum tags are i32 values (match scrutinees are validated as i32).
        # Non-i32 declarations must be rejected by the parser, not slip through
        # as a mismatched const node.
        for typ in ("i64", "u64", "f64", "bool", "str", "bytes"):
            with self.subTest(typ=typ):
                src = f"""
module m
enum E {{
  A
}}
graph main {{
  x: {typ} = E.A
  out result = x
}}
"""
                with self.assertRaises(NovaError) as ctx:
                    parse_text(src)
                self.assertIn("must be assigned to i32", str(ctx.exception))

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

    def test_ref_arm_helpers_follow_user_graph(self):
        # ref-return arm must use pending_helper_graphs like other arms
        src = """
module m
enum E {
  A
  B
}
graph main {
  pick: i32 = const 0
  x: i32 = const 10
  y: i32 = const 20
  r: i32 = match pick {
    A => x
    B => y
  }
  out result = r
}
"""
        mod = parse_text(src)
        self.assertEqual(mod["graphs"][0]["name"], "main")
        self.assertEqual(execute_module(mod, "main", {}, {}), {"result": 10})


    def test_match_helper_does_not_collide_with_suffixed_ret_input_names(self):
        # input names __ret and __ret_2 must not collide with helper ret id
        # (fallback candidate __ret_<len(pass_inputs)> would be __ret_2 here).
        src = """
module m
enum E {
  A
  B
}
graph main {
  input __ret: i32
  input __ret_2: i32
  r: i32 = match __ret {
    A => 1
    B => core.i32.add.checked(left: __ret, right: __ret_2)
  }
  out result = r
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": 0, "__ret_2": 5}), {"result": 1})
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": 1, "__ret_2": 5}), {"result": 6})

    def test_match_helper_does_not_collide_with_reserved_input_name(self):
        # graph input named __ret must not collide with match helper internal node
        src = """
module m
enum E {
  A
  B
}
graph main {
  input __ret: i32
  r: i32 = match __ret {
    A => 1
    B => 2
  }
  out result = r
}
"""
        mod = parse_text(src)
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": 0}), {"result": 1})
        self.assertEqual(execute_module(mod, "main", {}, {"__ret": 1}), {"result": 2})


if __name__ == "__main__":
    unittest.main()
