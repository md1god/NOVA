import unittest

from nova.core import execute_module
from nova.errors import NovaError
from nova.text import parse_text

MATCH = """ p: i32 = const 0
 r: i32 = match p {
 X => %d
 Y => %d
 }
 out o = r
"""


class EnumMatchScopingTests(unittest.TestCase):
    def test_two_graphs_may_reuse_a_match_name(self):
        source = ("enum A {\n X\n Y\n}\ngraph g {\n" + MATCH % (1, 2)
                  + "}\ngraph h {\n" + MATCH % (3, 4) + "}\n")
        module = parse_text(source)
        self.assertEqual(execute_module(module, "g"), {"o": 1})
        self.assertEqual(execute_module(module, "h"), {"o": 3})

    def test_variant_name_shared_between_enums(self):
        source = ("enum A {\n X\n Y\n}\nenum B {\n Z\n Y\n}\n"
                  "graph g {\n p: i32 = const 1\n r: i32 = match p {\n Z => 1\n Y => 2\n }\n out o = r\n}\n")
        self.assertEqual(execute_module(parse_text(source)), {"o": 2})

    def test_default_graph_is_the_user_graph_not_a_helper(self):
        source = "enum A {\n X\n Y\n}\ngraph g {\n" + MATCH % (1, 2) + "}\n"
        self.assertEqual(execute_module(parse_text(source)), {"o": 1})

    def test_identical_variant_sets_are_ambiguous(self):
        source = ("enum A {\n X\n Y\n}\nenum B {\n Y\n X\n}\ngraph g {\n" + MATCH % (1, 2) + "}\n")
        with self.assertRaises(NovaError):
            parse_text(source)


if __name__ == "__main__":
    unittest.main()
