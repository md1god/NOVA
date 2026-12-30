import math
import random
import unittest
from fractions import Fraction

from nova.core import DEFAULT_LIMITS, execute_module
from nova.errors import NovaError
from nova.numeric import NUM_OPS, mde_two_proportion, power_two_proportion
from nova.pybackend import execute_module_compiled
from nova.text import parse_text
from tools.power_reference_oracle import (calibration_cases, exact_fisher_power,
                                          mde_reference, power_reference)


class TwoProportionPowerTests(unittest.TestCase):
    def test_seeded_power_matches_independent_exact_fisher_oracle(self):
        args = (0.2, 0.5, 12, 120, 17, 0.05)
        expected = power_reference(*args)
        self.assertEqual(power_two_proportion(*args, "oracle", DEFAULT_LIMITS), expected)
        self.assertEqual(power_two_proportion(*args, "repeat", DEFAULT_LIMITS), expected)

    def test_calibration_edge_grid_matches_independent_oracle(self):
        # Exercise endpoint probabilities, small samples, and signed seed extremes.
        # The oracle uses exact Fraction Fisher probabilities and an independent RNG.
        cases = [
            (0.0, 1.0, 2, 17, -(2**31), 0.05),
            (0.0, 0.5, 3, 31, 2**31 - 1, 0.1),
            (0.25, 0.75, 4, 29, -1, 0.01),
            (0.5, 0.5, 5, 37, 0, 0.5),
            (0.9, 1.0, 6, 41, 123456789, 0.05),
        ]
        for args in cases:
            with self.subTest(args=args):
                expected = power_reference(*args)
                self.assertEqual(power_two_proportion(*args, "edge-grid", DEFAULT_LIMITS),
                                 expected)

    def test_deterministic_parameter_grid_matches_independent_oracle(self):
        # Deterministically broaden calibration beyond hand-picked boundary vectors.
        rng = random.Random(0x53322D35)
        probabilities = (0.0, 0.05, 0.2, 0.5, 0.8, 0.95, 1.0)
        seeds = (-(2**31), -1, 0, 1, 2**31 - 1)
        alphas = (0.01, 0.05, 0.1, 0.5)
        for index in range(24):
            args = (
                rng.choice(probabilities),
                rng.choice(probabilities),
                rng.randint(2, 7),
                rng.choice((11, 19, 31)),
                rng.choice(seeds),
                rng.choice(alphas),
            )
            with self.subTest(index=index, args=args):
                expected = power_reference(*args)
                self.assertEqual(power_two_proportion(*args, f"grid-{index}", DEFAULT_LIMITS),
                                 expected)

    def test_seeded_mde_matches_independent_oracle(self):
        args = (0.2, 0.65, 12, 120, 17, 0.05)
        expected = mde_reference(*args)
        actual = mde_two_proportion(*args, "oracle", DEFAULT_LIMITS)
        self.assertEqual(actual, expected)
        self.assertGreaterEqual(power_two_proportion(0.2, 0.2 + actual, 12, 120, 17,
                                                      0.05, "at-bound", DEFAULT_LIMITS), 0.65)
        step = 0.8 / (2**24)
        self.assertLess(power_two_proportion(0.2, 0.2 + actual - step, 12, 120, 17,
                                             0.05, "below-bound", DEFAULT_LIMITS), 0.65)

    def test_exact_fisher_decision_does_not_underflow_for_large_extreme_tables(self):
        self.assertEqual(power_two_proportion(0.0, 1.0, 200, 10, 9, 0.05,
                                               "extreme", DEFAULT_LIMITS), 1.0)

    def test_graph_executes_on_both_python_paths(self):
        source = """module s25
graph main {
 input control: f64
 input treatment: f64
 n: i32 = const 12
 simulations: i32 = const 120
 seed: i32 = const 17
 alpha: f64 = const 0.05
 result: f64 = core.stats.power.two_proportion(control_probability: control, treatment_probability: treatment, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
 out result = result
}
"""
        module = parse_text(source)
        inputs = {"control": 0.2, "treatment": 0.5}
        self.assertEqual(execute_module(module, inputs=inputs),
                         execute_module_compiled(module, inputs=inputs))
        self.assertEqual(execute_module(module, inputs=inputs)["result"],
                         power_reference(0.2, 0.5, 12, 120, 17, 0.05))

    def test_invalid_inputs_and_work_limit_fail_closed(self):
        with self.assertRaises(NovaError):
            power_two_proportion(-0.1, 0.5, 12, 120, 17, 0.05, "bad", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            power_two_proportion(True, 0.5, 12, 120, 17, 0.05, "bad-bool", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            power_two_proportion(0.2, 0.5, 12, 120, 2**31, 0.05, "bad-seed", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            power_two_proportion(0.2, 0.5, 1, 120, 17, 0.05, "bad", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            power_two_proportion(0.2, 0.5, 12, 0, 17, 0.05, "bad", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            power_two_proportion(0.2, 0.5, 12, 120, 17, 1.0, "bad", DEFAULT_LIMITS)
        limits = type(DEFAULT_LIMITS)(max_permutations=1000, max_permutation_work=100)
        with self.assertRaises(NovaError):
            mde_two_proportion(0.2, 0.8, 12, 120, 17, 0.05, "budget", limits)
        exact_24 = 24 * 120 * 12 * 3
        limits = type(DEFAULT_LIMITS)(max_permutations=1000, max_permutation_work=exact_24)
        with self.assertRaises(NovaError):
            mde_two_proportion(0.2, 0.8, 12, 120, 17, 0.05, "reserved-budget", limits)

    def test_extended_calibration_grid_matches_independent_oracle(self):
        # Broader independent-oracle calibration/coverage (fixed small grid).
        # Includes null (p0==p1), near-null, high/low endpoints, and signed seeds.
        power_cases = [
            (0.1, 0.1, 8, 64, 0, 0.05),      # null/size case
            (0.1, 0.3, 10, 80, 1, 0.05),
            (0.3, 0.7, 10, 64, -7, 0.05),
            (0.8, 0.2, 9, 50, 99, 0.1),
            (0.01, 0.99, 6, 40, 42, 0.05),
            (0.5, 0.6, 20, 60, 2**31 - 1, 0.05),
            (0.25, 0.25, 12, 75, -(2**31), 0.1),
        ]
        for args in power_cases:
            with self.subTest(kind="power", args=args):
                expected = power_reference(*args)
                actual = power_two_proportion(*args, "cal-grid", DEFAULT_LIMITS)
                self.assertEqual(actual, expected)
                self.assertGreaterEqual(actual, 0.0)
                self.assertLessEqual(actual, 1.0)

        mde_cases = [
            (0.2, 0.8, 12, 120, 17, 0.05),
            (0.1, 0.7, 10, 80, 5, 0.1),
            (0.5, 0.9, 15, 60, -3, 0.05),
            (0.0, 0.8, 8, 50, 123, 0.05),
        ]
        for args in mde_cases:
            with self.subTest(kind="mde", args=args):
                p0, target_power, n, sims, seed, alpha = args
                expected = mde_reference(*args)
                actual = mde_two_proportion(*args, "cal-grid", DEFAULT_LIMITS)
                self.assertEqual(actual, expected)
                self.assertGreater(actual, 0.0)
                self.assertLessEqual(p0 + actual, 1.0)
                self.assertGreaterEqual(
                    power_two_proportion(p0, p0 + actual, n, sims, seed, alpha, "mde-at", DEFAULT_LIMITS),
                    target_power)
                step = (1.0 - p0) / (2**24)
                below = p0 + actual - step
                self.assertLess(
                    power_two_proportion(p0, below, n, sims, seed, alpha, "mde-below", DEFAULT_LIMITS),
                    target_power)

    def test_oversized_integer_inputs_fail_as_nova_errors(self):
        huge = 10 ** 400
        for control, treatment, alpha in (
            (huge, 0.5, 0.05),
            (0.2, huge, 0.05),
            (0.2, 0.5, huge),
        ):
            with self.subTest(control=type(control).__name__,
                              treatment=type(treatment).__name__, alpha=type(alpha).__name__):
                with self.assertRaises(NovaError):
                    power_two_proportion(control, treatment, 12, 120, 17,
                                         alpha, "oversized", DEFAULT_LIMITS)

        with self.assertRaises(NovaError):
            mde_two_proportion(huge, 0.8, 12, 120, 17, 0.05,
                               "oversized-control", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            mde_two_proportion(0.2, huge, 12, 120, 17, 0.05,
                               "oversized-target", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            mde_two_proportion(0.2, 0.8, 12, 120, 17, huge,
                               "oversized-alpha", DEFAULT_LIMITS)

    def test_unattainable_mde_is_not_reported_as_a_number(self):
        with self.assertRaises(NovaError):
            mde_two_proportion(0.2, 0.999, 2, 20, 17, 0.05, "unattainable", DEFAULT_LIMITS)

    def test_exact_fisher_power_calibrates_endpoints_and_null_size(self):
        alpha = Fraction.from_float(0.05)
        for n in (2, 5, 10):
            self.assertEqual(exact_fisher_power(0.0, 0.0, n, 0.05), 0)
            self.assertEqual(exact_fisher_power(1.0, 1.0, n, 0.05), 0)
        self.assertEqual(exact_fisher_power(0.0, 1.0, 10, 0.01), 1)
        for probability in (0.1, 0.25, 0.5, 0.8):
            for n in (2, 5, 8):
                self.assertLessEqual(exact_fisher_power(probability, probability, n, 0.05), alpha)

    def test_monte_carlo_power_within_hoeffding_calibration_band(self):
        simulations = 20000
        tolerance = math.sqrt(math.log(2.0 / 1e-12) / (2 * simulations))
        cases = [
            (0.2, 0.5, 10, 17, 0.05),
            (0.1, 0.1, 8, -11, 0.05),
            (0.5, 0.65, 12, 2**31 - 1, 0.1),
            (0.0, 1.0, 10, 9, 0.01),
            (0.0, 0.0, 10, 3, 0.05),
        ]
        for p0, p1, n, seed, alpha in cases:
            with self.subTest(p0=p0, p1=p1, n=n, seed=seed, alpha=alpha):
                exact = float(exact_fisher_power(p0, p1, n, alpha))
                empirical = power_two_proportion(p0, p1, n, simulations, seed, alpha,
                                                 "hoeffding", DEFAULT_LIMITS)
                self.assertAlmostEqual(empirical, exact, delta=tolerance)

    def test_oracle_calibration_cases_match_both_python_paths(self):
        power_cases, mde_cases = calibration_cases()
        self.assertGreaterEqual(len(power_cases), 24)
        self.assertGreaterEqual(len(mde_cases), 8)
        power_module = parse_text("""module s25power
graph main {
  input control: f64
  input treatment: f64
  input n: i32
  input simulations: i32
  input seed: i32
  input alpha: f64
  result: f64 = core.stats.power.two_proportion(control_probability: control, treatment_probability: treatment, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  out result = result
}
""")
        mde_module = parse_text("""module s25mde
graph main {
  input control: f64
  input target: f64
  input n: i32
  input simulations: i32
  input seed: i32
  input alpha: f64
  result: f64 = core.stats.mde.two_proportion(control_probability: control, target_power: target, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  out result = result
}
""")
        for p0, p1, n, simulations, seed, alpha in power_cases:
            inputs = {"control": p0, "treatment": p1, "n": n, "simulations": simulations,
                      "seed": seed, "alpha": alpha}
            with self.subTest(kind="power", args=(p0, p1, n, simulations, seed, alpha)):
                expected = power_reference(p0, p1, n, simulations, seed, alpha)
                self.assertEqual(
                    power_two_proportion(p0, p1, n, simulations, seed, alpha,
                                         "calibration", DEFAULT_LIMITS),
                    expected)
                self.assertEqual(execute_module(power_module, inputs=inputs)["result"], expected)
                self.assertEqual(
                    execute_module_compiled(power_module, inputs=inputs)["result"], expected)
        for p0, target, n, simulations, seed, alpha in mde_cases:
            inputs = {"control": p0, "target": target, "n": n, "simulations": simulations,
                      "seed": seed, "alpha": alpha}
            with self.subTest(kind="mde", args=(p0, target, n, simulations, seed, alpha)):
                expected = mde_reference(p0, target, n, simulations, seed, alpha)
                self.assertEqual(
                    mde_two_proportion(p0, target, n, simulations, seed, alpha,
                                       "calibration", DEFAULT_LIMITS),
                    expected)
                self.assertEqual(execute_module(mde_module, inputs=inputs)["result"], expected)
                self.assertEqual(
                    execute_module_compiled(mde_module, inputs=inputs)["result"], expected)

    def test_wasm_scope_explicitly_excludes_both_power_operations(self):
        from nova import wasm

        for op in ("core.stats.power.two_proportion", "core.stats.mde.two_proportion"):
            self.assertIn(op, NUM_OPS)
            self.assertNotIn(op, wasm.SUPPORTED_OPS)
        source = """module wasmscope
graph main {
  control: f64 = const 0.2
  treatment: f64 = const 0.5
  target: f64 = const 0.65
  n: i32 = const 12
  simulations: i32 = const 120
  seed: i32 = const 17
  alpha: f64 = const 0.05
  power: f64 = core.stats.power.two_proportion(control_probability: control, treatment_probability: treatment, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  mde: f64 = core.stats.mde.two_proportion(control_probability: control, target_power: target, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  out power = power
  out mde = mde
}
"""
        with self.assertRaises(wasm.WasmUnsupported):
            wasm.execute_module_wasm(parse_text(source), None, None, {})


if __name__ == "__main__":
    unittest.main()
