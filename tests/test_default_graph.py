import unittest

from nova.core import default_graph_name, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt
from nova.text import parse_text

SRC = """module m
graph helper {
  input a: i32
  out a = a
}
graph main {
  one: i32 = const 1
  out one = one
}
"""


class DefaultGraph(unittest.TestCase):
    def test_prefers_main_else_first(self):
        self.assertEqual(default_graph_name(["helper", "main"]), "main")
        self.assertEqual(default_graph_name(["first", "second"]), "first")

    def test_all_runners_agree(self):
        module = parse_text(SRC)
        self.assertEqual(execute_module(module), {"one": 1})
        self.assertEqual(execute_module_compiled(module), {"one": 1})
        self.assertEqual(make_receipt(module)["graph"], "main")


if __name__ == "__main__":
    unittest.main()
