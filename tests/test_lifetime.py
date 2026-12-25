import copy
import unittest

from nova.core import NovaError, execute_module
from nova.receipt import make_receipt
from nova.text import parse_text


class LifetimeBehaviorTests(unittest.TestCase):
    def test_f64a_input_is_copied_and_caller_list_not_mutated(self):
        module = parse_text(
            """
graph g {
  input xs: f64[]
  out ys = xs
}
"""
        )
        xs = [1.0, 2.0, 3.0]
        result = execute_module(module, None, {}, {"xs": xs})

        # Exported result is a new list value, not the caller's mutable object.
        self.assertEqual(result["ys"], [1.0, 2.0, 3.0])
        self.assertIsNot(result["ys"], xs)

        # Mutating the caller's input after execution does not affect the result.
        xs.append(99.0)
        self.assertEqual(result["ys"], [1.0, 2.0, 3.0])

        # Mutating the exported result does not affect a fresh execution.
        result["ys"].append(42.0)
        again = execute_module(module, None, {}, {"xs": [1.0, 2.0, 3.0]})
        self.assertEqual(again["ys"], [1.0, 2.0, 3.0])

    def test_append_produces_new_array_value_without_mutating_original(self):
        module = parse_text(
            """
graph g {
  input xs: f64[]
  one: f64 = const 4.0
  ys: f64[] = core.f64a.append(array: xs, value: one)
  out original = xs
  out appended = ys
}
"""
        )
        result = execute_module(module, None, {}, {"xs": [1.0, 2.0, 3.0]})
        self.assertEqual(result["original"], [1.0, 2.0, 3.0])
        self.assertEqual(result["appended"], [1.0, 2.0, 3.0, 4.0])
        self.assertIsNot(result["original"], result["appended"])

    def test_runtime_error_fails_closed_without_partial_result(self):
        module = parse_text(
            """
graph g {
  a: i32 = const 1
  b: i32 = const 0
  q: i32 = core.i32.div.checked(left: a, right: b)
  out q = q
}
"""
        )
        with self.assertRaises(NovaError):
            execute_module(module)

    def test_budget_exhaustion_fails_closed_without_partial_result(self):
        module = parse_text(
            """
graph g {
  a: i32 = const 1
  b: i32 = const 2
  c: i32 = core.i32.add.checked(left: a, right: b)
  out c = c
}
"""
        )
        from nova.core import Budget

        with self.assertRaises(NovaError):
            execute_module(module, None, {}, {}, budget=Budget(max_steps=0))

    def test_make_receipt_does_not_mutate_caller_module_dict(self):
        module = parse_text(
            """
graph g {
  input x: i32
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out y = y
}
"""
        )
        before = copy.deepcopy(module)
        receipt = make_receipt(module, "g", {"x": 41})

        self.assertEqual(module, before)
        self.assertEqual(receipt["graph"], "g")
        self.assertEqual(receipt["result"], {"y": 42})


if __name__ == "__main__":
    unittest.main()
