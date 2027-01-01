import json
import unittest

from nova.core import execute_module, validate_module
from nova.errors import NovaError
from nova.text import parse_text


STRUCT_SOURCE = """module struct_demo
struct Point {
  x: i32
  y: i32
}
graph main {
  a: i32 = const 2
  b: i32 = const 3
  point: Point = Point(x: a, y: b)
  sum: i32 = core.i32.add.checked(left: point.x, right: point.y)
  out result = sum
}
"""

PLAIN_SOURCE = """module struct_demo
graph main {
  a: i32 = const 2
  b: i32 = const 3
  sum: i32 = core.i32.add.checked(left: a, right: b)
  out result = sum
}
"""


class TextStructTests(unittest.TestCase):
    def test_struct_fields_lower_to_existing_node_references(self):
        module = parse_text(STRUCT_SOURCE)
        self.assertEqual(module, parse_text(PLAIN_SOURCE))
        self.assertEqual(
            execute_module(module),
            {"result": 5},
        )
        self.assertEqual(
            set(validate_module(module)["main"]),
            {"a", "b", "sum"},
        )

    def test_struct_aliases_resolve_in_outputs_and_contracts(self):
        source = """struct Check {
  allowed: bool
  value: i32
}
graph main {
  ok: bool = const true
  value: i32 = const 17
  check: Check = Check(allowed: ok, value: value)
  require check.allowed
  ensure check.allowed
  out result = check.value
}
"""
        module = parse_text(source)
        graph = module["graphs"][0]
        self.assertEqual(graph["requires"], ["ok"])
        self.assertEqual(graph["ensures"], ["ok"])
        self.assertEqual(graph["outputs"], {"result": "value.value"})
        self.assertEqual(execute_module(module), {"result": 17})

    def test_constructor_rejects_missing_and_extra_fields(self):
        missing = """struct Point {
  x: i32
  y: i32
}
graph main {
  a: i32 = const 1
  p: Point = Point(x: a)
  out result = a
}
"""
        extra = """struct Point {
  x: i32
}
graph main {
  a: i32 = const 1
  p: Point = Point(x: a, y: a)
  out result = a
}
"""
        with self.assertRaisesRegex(NovaError, "expects fields"):
            parse_text(missing)
        with self.assertRaisesRegex(NovaError, "expects fields"):
            parse_text(extra)

    def test_constructor_rejects_field_type_mismatch(self):
        source = """struct Point {
  x: i32
  y: i32
}
graph main {
  a: i64 = const 1
  b: i32 = const 2
  p: Point = Point(x: a, y: b)
  out result = b
}
"""
        with self.assertRaisesRegex(NovaError, "expects i32, got i64"):
            parse_text(source)

    def test_duplicate_struct_fields_and_empty_structs_are_rejected(self):
        duplicate = """struct Point {
  x: i32
  x: i32
}
graph main {
  a: i32 = const 1
  out result = a
}
"""
        empty = """struct Empty {
}
graph main {
  a: i32 = const 1
  out result = a
}
"""
        with self.assertRaisesRegex(NovaError, "duplicate field"):
            parse_text(duplicate)
        with self.assertRaisesRegex(NovaError, "at least one field"):
            parse_text(empty)


    def test_struct_rejects_unknown_and_non_scalar_field_types(self):
        for field_type in ("MadeUp", "f64[]", "tensor"):
            with self.subTest(field_type=field_type):
                source = f"""struct Invalid {{
  value: {field_type}
}}
graph main {{
  item: i32 = const 1
  out result = item
}}
"""
                with self.assertRaisesRegex(NovaError, "not a supported scalar type"):
                    parse_text(source)

    def test_unterminated_struct_is_rejected(self):
        source = """struct Point {
  x: i32
"""
        with self.assertRaisesRegex(NovaError, "missing its closing"):
            parse_text(source)

    def test_struct_and_function_names_cannot_collide(self):
        source = """struct Same {
  x: i32
}
fn Same(a: i32) -> i32 {
  return a
}
graph main {
  a: i32 = const 1
  out result = a
}
"""
        with self.assertRaisesRegex(NovaError, "duplicate type/fn name"):
            parse_text(source)

    def test_struct_aliases_are_scoped_to_each_graph(self):
        source = """struct Point {
  x: i32
}
graph first {
  a: i32 = const 1
  point: Point = Point(x: a)
  out result = point.x
}
graph second {
  b: i32 = const 2
  sum: i32 = core.i32.add.checked(left: point.x, right: b)
  out result = sum
}
"""
        module = parse_text(source)
        second = module["graphs"][1]
        self.assertEqual(second["nodes"][1]["inputs"]["left"], "point.x")
        with self.assertRaises(NovaError):
            validate_module(module)


    def test_struct_binding_name_cannot_be_reused_by_a_later_node(self):
        source = """struct Point {
  x: i32
}
graph main {
  value: i32 = const 1
  point: Point = Point(x: value)
  point: i32 = const 2
  out result = point.x
}
"""
        with self.assertRaisesRegex(NovaError, "duplicate graph value name 'point'"):
            parse_text(source)

    def test_struct_binding_name_cannot_be_reused_by_a_later_input(self):
        source = """struct Point {
  x: i32
}
graph main {
  value: i32 = const 1
  point: Point = Point(x: value)
  input point: i32
  out result = point.x
}
"""
        with self.assertRaisesRegex(NovaError, "duplicate graph value name 'point'"):
            parse_text(source)

    def test_struct_field_named_internal_marker_is_not_reserved(self):
        source = """struct Marker {
  __struct__: i32
}
graph main {
  source: i32 = const 7
  marker: Marker = Marker(__struct__: source)
  out result = marker.__struct__
}
"""
        module = parse_text(source)
        self.assertEqual(module["graphs"][0]["outputs"], {"result": "source.value"})
        self.assertEqual(execute_module(module), {"result": 7})

    def test_struct_aliases_resolve_in_inlined_function_arguments(self):
        source = """fn add2(a: i32, b: i32) -> i32 {
  sum: i32 = core.i32.add.checked(left: a, right: b)
  return sum
}
struct Pair {
  left: i32
  right: i32
}
graph main {
  first: i32 = const 2
  second: i32 = const 3
  pair: Pair = Pair(left: first, right: second)
  total: i32 = add2(a: pair.left, b: pair.right)
  out result = total
}
"""
        module = parse_text(source)
        self.assertEqual(execute_module(module), {"result": 5})

    def test_struct_declarations_do_not_add_core_nodes_or_change_plain_programs(self):
        with_struct = parse_text(STRUCT_SOURCE)
        without_struct = parse_text(PLAIN_SOURCE)
        self.assertEqual(
            json.dumps(with_struct, sort_keys=True),
            json.dumps(without_struct, sort_keys=True),
        )
        self.assertEqual(
            [node["op"] for node in with_struct["graphs"][0]["nodes"]],
            ["core.const", "core.const", "core.i32.add.checked"],
        )


if __name__ == "__main__":
    unittest.main()
