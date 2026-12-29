import shutil
import unittest

from nova.core import Budget, NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text
from nova.wasm import execute_module_wasm


SOURCE = """module control_flow
graph body {
  input x: i64
  input limit: i64
  one: i64 = const 1
  next_x: i64 = core.i64.add.checked(left: x, right: one)
  continue_loop: bool = core.i64.le(left: next_x, right: limit)
  out continue = continue_loop
  out next_x = next_x
}
graph positive {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph negative {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.sub.checked(left: x, right: one)
  out value = value
}
graph main {
  input start: i64
  input limit: i64
  input choose_positive: bool
  folded: i64 = core.loop.fold(x: start, limit: limit, @body: body, @max_iters: 8, @result: x)
  result: i64 = core.region.if(condition: choose_positive, x: folded, @then: positive, @else: negative)
  out result = result
}
"""


class RuntimeControlFlowTests(unittest.TestCase):
    def test_bounded_fold_and_lazy_conditional_compose_across_backends(self):
        module = parse_text(SOURCE)
        backends = [execute_module, execute_module_compiled]
        if shutil.which("node"):
            backends.append(execute_module_wasm)
        for backend in backends:
            with self.subTest(backend=backend.__name__):
                self.assertEqual(
                    backend(module, "main", {}, {
                        "start": 1, "limit": 3, "choose_positive": True,
                    }),
                    {"result": 4},
                )
                self.assertEqual(
                    backend(module, "main", {}, {
                        "start": 1, "limit": 3, "choose_positive": False,
                    }),
                    {"result": 2},
                )

    def test_loop_limit_and_work_budget_fail_closed(self):
        module = parse_text(SOURCE.replace("@max_iters: 8", "@max_iters: 1"))
        inputs = {"start": 1, "limit": 3, "choose_positive": True}
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "iteration limit"):
                backend(module, "main", {}, inputs)
        module = parse_text(SOURCE)
        with self.assertRaisesRegex(NovaError, "budget"):
            execute_module(module, "main", {}, inputs, budget=Budget(max_steps=5))

    def test_receipt_replays_the_same_control_flow_result(self):
        module = parse_text(SOURCE)
        receipt = make_receipt(module, "main", {
            "start": 1, "limit": 3, "choose_positive": True,
        })
        self.assertEqual(receipt["result"], {"result": 4})
        self.assertEqual(verify_receipt(receipt), [])


if __name__ == "__main__":
    unittest.main()
