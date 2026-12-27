import unittest

from nova.core import NovaError, default_graph_name, execute_module
from nova.pybackend import compile_graph as compile_python_graph, execute_module_compiled
from nova.receipt import make_receipt
from nova.text import parse_text
from nova.wasm import compile_graph as compile_wasm_graph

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

    def test_explicit_empty_graph_name_is_rejected_by_every_runner(self):
        module = parse_text(SRC)
        runners = (
            ("interpreter", lambda: execute_module(module, "")),
            ("compiled Python", lambda: execute_module_compiled(module, "")),
            ("receipt", lambda: make_receipt(module, "")),
            ("Python compiler", lambda: compile_python_graph(module, "")),
            ("WASM compiler", lambda: compile_wasm_graph(module, "")),
        )
        for name, run in runners:
            with self.subTest(runner=name), self.assertRaisesRegex(NovaError, "Unknown graph ''"):
                run()


if __name__ == "__main__":
    unittest.main()
