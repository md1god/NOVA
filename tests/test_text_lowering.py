import unittest

from nova.core import execute_module, validate_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text


SOURCE = """module lowering
graph main {
  input left: i32
  input right: i32
  sum: i32 = core.i32.add.checked(left: left, right: right)
  positive: bool = core.i32.gt(left: sum, right: zero)
  zero: i32 = const 0
  out result = sum
  out is_positive = positive
}
"""


class TextLoweringTests(unittest.TestCase):
    def test_text_parses_to_the_existing_versioned_core_graph(self):
        module = parse_text(SOURCE)
        self.assertEqual(module["format"], "nova.graph/0.1")
        self.assertEqual(module["module"], "lowering")
        self.assertEqual(
            [(node["id"], node["op"], node["outputs"]["value"])
             for node in module["graphs"][0]["nodes"]],
            [
                ("left", "core.input", "i32"),
                ("right", "core.input", "i32"),
                ("sum", "core.i32.add.checked", "i32"),
                ("positive", "core.i32.gt", "bool"),
                ("zero", "core.const", "i32"),
            ],
        )
        order = validate_module(module)["main"]
        self.assertEqual(set(order), {"left", "right", "zero", "sum", "positive"})
        positions = {node_id: index for index, node_id in enumerate(order)}
        self.assertLess(positions["left"], positions["sum"])
        self.assertLess(positions["right"], positions["sum"])
        self.assertLess(positions["sum"], positions["positive"])
        self.assertLess(positions["zero"], positions["positive"])

    def test_text_and_core_graph_use_the_same_execution_and_receipt_contract(self):
        module = parse_text(SOURCE)
        inputs = {"left": 20, "right": 22}
        expected = {"result": 42, "is_positive": True}
        self.assertEqual(execute_module(module, inputs=inputs), expected)
        self.assertEqual(execute_module_compiled(module, inputs=inputs), expected)
        receipt = make_receipt(module, "main", inputs)
        self.assertEqual(receipt["result"], expected)
        self.assertEqual(verify_receipt(receipt), [])

    def test_no_text_only_operation_or_second_runtime_is_introduced(self):
        module = parse_text(SOURCE)
        registered = {
            "core.const", "core.input", "core.i32.add.checked", "core.i32.gt",
        }
        for node in module["graphs"][0]["nodes"]:
            self.assertIn(node["op"], registered)
            self.assertEqual(node["version"], 1)


if __name__ == "__main__":
    unittest.main()
