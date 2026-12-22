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

    def test_work_budget_counts_permutations(self):
        # 200 permutations x 5 elements = 1000 units: a budget of 500 must abort.
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(_module(), None, None, INPUTS, budget=Budget(max_work=500))


if __name__ == "__main__":
    unittest.main()
