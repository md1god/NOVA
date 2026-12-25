import unittest

from nova.core import Budget, DEFAULT_LIMITS, Limits, execute_module
from nova.errors import NovaError
from nova.numeric import mde_two_proportion, power_two_proportion
from nova.pybackend import execute_module_compiled
from nova.text import parse_text
from tools.power_mde_reference_oracle import mde as oracle_mde, power as oracle_power


def run(op, inputs, backend=execute_module, limits=DEFAULT_LIMITS, budget=None):
    source = """module power_test
graph main {
 input n1: i32
 input n2: i32
 input p1: f64
 input p2: f64
 input resamples: i32
 input seed: i32
 input alpha: f64
 result: f64 = OP
 out result = result
}
""".replace("OP", op)
    kwargs = {"inputs": inputs, "limits": limits}
    if budget is not None:
        kwargs["budget"] = budget
    return backend(parse_text(source), **kwargs)["result"]


class PowerMDETests(unittest.TestCase):
    def test_power_matches_independent_oracle_and_is_seeded(self):
        args = (100, 100, 0.2, 0.45, 2500, 12345, 0.05)
        expected = oracle_power(*args)
        self.assertEqual(power_two_proportion(*args, "oracle", DEFAULT_LIMITS), expected)
        self.assertEqual(power_two_proportion(*args, "oracle", DEFAULT_LIMITS),
                         power_two_proportion(*args, "oracle", DEFAULT_LIMITS))
        inputs = dict(zip(("n1", "n2", "p1", "p2", "resamples", "seed", "alpha"), args))
        call = "core.stats.power.two_proportion(n1: n1, n2: n2, p1: p1, p2: p2, resamples: resamples, seed: seed, alpha: alpha)"
        for backend in (execute_module, execute_module_compiled):
            self.assertEqual(run(call, inputs, backend), expected)

    def test_null_calibration_and_alternative_power(self):
        null_power = oracle_power(100, 100, 0.2, 0.2, 5000, 991, 0.05)
        alternative_power = oracle_power(100, 100, 0.2, 0.45, 5000, 991, 0.05)
        self.assertGreaterEqual(null_power, 0.03)
        self.assertLessEqual(null_power, 0.07)
        self.assertGreater(alternative_power, 0.8)

    def test_mde_matches_independent_oracle_and_is_reproducible(self):
        args = (80, 80, 0.2, 0.8, 1000, 77, 0.05)
        expected = oracle_mde(*args)
        self.assertEqual(mde_two_proportion(*args, "mde", DEFAULT_LIMITS), expected)
        self.assertEqual(mde_two_proportion(*args, "mde", DEFAULT_LIMITS), expected)

    def test_execution_budget_counts_power_simulation_work(self):
        inputs = {"n1": 100, "n2": 100, "p1": 0.2, "p2": 0.45,
                  "resamples": 100, "seed": 1, "alpha": 0.05}
        call = "core.stats.power.two_proportion(n1: n1, n2: n2, p1: p1, p2: p2, resamples: resamples, seed: seed, alpha: alpha)"
        with self.assertRaises(NovaError):
            run(call, inputs, budget=Budget(max_work=1000))

    def test_mde_runtime_budget_includes_feasibility_check_and_all_rounds(self):
        exact_bisection_only = Limits(max_power_work=100 * 160 * 32)
        with self.assertRaises(NovaError):
            mde_two_proportion(80, 80, 0.2, 0.8, 100, 77, 0.05,
                               "budget", exact_bisection_only)

    def test_mde_runtime_budget_includes_all_search_rounds(self):
        tight = Limits(max_power_work=1000)
        with self.assertRaises(NovaError):
            mde_two_proportion(80, 80, 0.2, 0.8, 100, 77, 0.05, "budget", tight)

    def test_invalid_parameters_fail_closed(self):
        cases = [
            (1, 100, 0.2, 0.4, 100, 1, 0.05),
            (100, 100, -0.1, 0.4, 100, 1, 0.05),
            (100, 100, True, 0.4, 100, 1, 0.05),
            (100, 100, 0.2, 0.4, 100, 1, 0.025),
            (100, 100, 0.2, 0.4, 0, 1, 0.05),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(NovaError):
                power_two_proportion(*args, "invalid", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            mde_two_proportion(100, 100, 0.2, 1.0, 100, 1, 0.05, "invalid", DEFAULT_LIMITS)


if __name__ == "__main__":
    unittest.main()
