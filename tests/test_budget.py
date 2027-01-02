import unittest

from nova.core import Budget, execute_module
from nova.errors import NovaError
from nova.text import parse_text


def _module():
    return parse_text("""module perm
graph main {
  input x: f64[]
  input y: f64[]
  b: i32 = const 200
  seed: i32 = const 7
  p: f64 = core.stats.permutation_test.corr(x: x, y: y, permutations: b, seed: seed)
  out p = p
}
""")


INPUTS = {"x": [1.0, 2.0, 3.0, 4.0, 5.0], "y": [2.0, 1.0, 4.0, 3.0, 5.0]}


class BudgetTests(unittest.TestCase):
    def test_no_budget_runs(self):
        self.assertIn("p", execute_module(_module(), None, None, INPUTS))

    def test_generous_budget_same_result(self):
        a = execute_module(_module(), None, None, INPUTS)
        b = execute_module(_module(), None, None, INPUTS, budget=Budget(100, 10_000))
        self.assertEqual(a, b)

    def test_step_budget_fails_closed(self):
        with self.assertRaisesRegex(NovaError, "step budget"):
            execute_module(_module(), None, None, INPUTS, budget=Budget(max_steps=3))

    def test_work_budget_counts_every_node(self):
        module = parse_text("""module small
graph main {
  input x: i32
  one: i32 = const 1
  sum: i32 = core.i32.add.checked(left: x, right: one)
  out result = sum
}
""")
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, {"x": 1}, budget=Budget(max_work=2))
        self.assertEqual(
            execute_module(module, None, None, {"x": 1}, budget=Budget(max_work=3)),
            {"result": 2},
        )

    def test_work_budget_counts_permutations(self):
        # Resampling work (200 x 5) plus node and array-input work exceeds this budget.
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(_module(), None, None, INPUTS, budget=Budget(max_work=500))




class MemoryEstimateTests(unittest.TestCase):
    def test_non_ascii_string_estimate_is_conservative(self):
        # "é" is 1 code point but 2 bytes in UTF-8; estimate must not undercount bytes.
        module = parse_text("""module m
graph main {
  s: str = const "é"
  out s = s
}
""")
        from nova.limits import Budgets, BudgetMeter, BudgetExceeded
        with self.assertRaises(BudgetExceeded):
            execute_module(module, None, None, {}, budget_meter=BudgetMeter(Budgets(memory_bytes=1)))


class MemoryBudgetTests(unittest.TestCase):
    def test_cells_budget_fails_closed(self):
        # inputs x and y hold 5 cells each; constants and results add more.
        with self.assertRaisesRegex(NovaError, "memory budget"):
            execute_module(_module(), None, None, INPUTS, budget=Budget(max_cells=10))

    def test_cells_budget_generous_same_result(self):
        a = execute_module(_module(), None, None, INPUTS)
        b = execute_module(_module(), None, None, INPUTS, budget=Budget(max_cells=13))
        self.assertEqual(a, b)

    def test_exact_boundary(self):
        # 5 + 5 + 1 + 1 + 1 cells in total: 13 passes (above), 12 fails.
        with self.assertRaisesRegex(NovaError, "memory budget"):
            execute_module(_module(), None, None, INPUTS, budget=Budget(max_cells=12))


class LoopCellBudgetTests(unittest.TestCase):
    def _module(self):
        return parse_text("""module m
graph step {
  input i: i32
  input limit: i32
  one: i32 = const 1
  next: i32 = core.i32.add.checked(left: i, right: one)
  cont: bool = core.i32.lt(left: i, right: limit)
  out continue = cont
  out next_i = next
  out next_limit = limit
}
graph main {
  input limit: i32
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, limit: limit, @body: step, @max_iters: 100, @result: i)
  out r = r
}
""")

    def test_loop_body_cells_not_accumulated_across_iterations(self):
        module = self._module()
        with self.assertRaisesRegex(NovaError, "memory budget"):
            execute_module(module, "main", None, {"limit": 10}, budget=Budget(max_cells=6))
        self.assertEqual(execute_module(module, "main", None, {"limit": 10}, budget=Budget(max_cells=7)),
                         {"r": 10})

    def test_loop_body_cell_budget_same_result_across_limits(self):
        module = self._module()
        for limit in (0, 1, 99):
            with self.subTest(limit=limit):
                self.assertEqual(
                    execute_module(module, "main", None, {"limit": limit}, budget=Budget(max_cells=7)),
                    {"r": limit})


def _mean_difference_module(bootstrap: bool):
    if bootstrap:
        operation = ("ci: f64[] = core.stats.bootstrap_ci.mean_diff("
                     "x: x, y: y, resamples: b, seed: seed, alpha: alpha)")
        constants = "  alpha: f64 = const 0.1\n"
        result_name = "ci"
    else:
        operation = ("p: f64 = core.stats.permutation_test.mean_diff("
                     "x: x, y: y, permutations: b, seed: seed)")
        constants = ""
        result_name = "p"
    return parse_text(
        "module unequal_samples\ngraph main {\n"
        "  input x: f64[]\n"
        "  input y: f64[]\n"
        "  b: i32 = const 3\n"
        "  seed: i32 = const 11\n"
        + constants
        + "  " + operation + "\n"
        + f"  out result = {result_name}\n"
        + "}\n"
    )


UNEQUAL_SAMPLE_INPUTS = {
    "x": [1.0, 2.0],
    "y": [1.0, 2.0, 3.0, 4.0, 5.0],
}


class MedianBootstrapWorkBudgetTests(unittest.TestCase):
    def test_bootstrap_median_budget_counts_resamples_times_sample_size(self):
        module = parse_text("""module median_bootstrap
graph main {
  input x: f64[]
  b: i32 = const 3
  seed: i32 = const 11
  alpha: f64 = const 0.1
  ci: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: b, seed: seed, alpha: alpha)
  out result = ci
}
""")
        inputs = {"x": [1.0, 2.0, 3.0, 4.0]}
        # 5 node units + 4 array elements + 3 resamples * 4 sample elements.
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, inputs, budget=Budget(max_work=20))
        self.assertEqual(
            len(execute_module(module, None, None, inputs, budget=Budget(max_work=21))["result"]),
            2,
        )


class MeanDifferenceWorkBudgetTests(unittest.TestCase):
    def test_permutation_mean_diff_budget_uses_both_sample_lengths(self):
        module = _mean_difference_module(bootstrap=False)
        # 5 node units + 7 array elements + 3 * (2 + 5) resampling units.
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, UNEQUAL_SAMPLE_INPUTS, budget=Budget(max_work=32))
        self.assertIn(
            "result",
            execute_module(module, None, None, UNEQUAL_SAMPLE_INPUTS, budget=Budget(max_work=33)),
        )

    def test_bootstrap_mean_diff_budget_uses_both_sample_lengths(self):
        module = _mean_difference_module(bootstrap=True)
        # 6 node units + 7 array elements + 3 * (2 + 5) resampling units.
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, UNEQUAL_SAMPLE_INPUTS, budget=Budget(max_work=33))
        self.assertIn(
            "result",
            execute_module(module, None, None, UNEQUAL_SAMPLE_INPUTS, budget=Budget(max_work=34)),
        )

if __name__ == "__main__":
    unittest.main()
