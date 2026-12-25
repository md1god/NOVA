from __future__ import annotations

import math
import unittest
from fractions import Fraction

from nova import NovaError
from nova.core import execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


def run_both(src: str, inputs: dict | None = None) -> dict:
    module = parse_text(src)
    ref = execute_module(module, inputs=inputs)
    py = execute_module_compiled(module, inputs=inputs)
    assert ref == py
    return ref


class CategoricalStatsTests(unittest.TestCase):
    def test_fisher_exact_golden_2x2(self):
        src = """
module m
graph main {
  a: i32 = const 1
  b: i32 = const 9
  c: i32 = const 9
  d: i32 = const 1
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        out = run_both(src)
        # Exact two-sided p (probability <= observed) for margins 10,10,10,10.
        self.assertAlmostEqual(out["p"], 0.001093333910671372, places=15)

    def test_fisher_exact_symmetry_and_bounds(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        cases = [
            ({"a": 5, "b": 5, "c": 5, "d": 5}, 1.0),
            ({"a": 0, "b": 10, "c": 10, "d": 0}, 1.082508822446903e-05),
            ({"a": 10, "b": 0, "c": 0, "d": 10}, 1.082508822446903e-05),
        ]
        for inputs, expected in cases:
            with self.subTest(inputs=inputs):
                out = run_both(src, inputs)
                self.assertAlmostEqual(out["p"], expected, places=15)
                self.assertGreaterEqual(out["p"], 0.0)
                self.assertLessEqual(out["p"], 1.0)

    def test_fisher_exact_rejects_bad_tables(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        bad = [
            {"a": -1, "b": 1, "c": 1, "d": 1},
            {"a": 0, "b": 0, "c": 1, "d": 1},
            {"a": 1, "b": 1, "c": 0, "d": 0},
        ]
        for inputs in bad:
            with self.subTest(inputs=inputs):
                with self.assertRaises(NovaError):
                    run_both(src, inputs)

    def test_chi_square_golden_2x2(self):
        src = """
module m
graph main {
  a: i32 = const 1
  b: i32 = const 9
  c: i32 = const 9
  d: i32 = const 1
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        out = run_both(src)
        # Pearson chi-square statistic = 12.8 (df=1), p = erfc(sqrt(stat/2)).
        stat = 12.8
        self.assertAlmostEqual(out["p"], math.erfc(math.sqrt(stat / 2.0)), places=15)
        self.assertAlmostEqual(out["p"], 0.00034661935113466686, places=15)

    def test_chi_square_symmetry_and_zero_effect(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        same = run_both(src, {"a": 5, "b": 5, "c": 5, "d": 5})
        self.assertAlmostEqual(same["p"], 1.0, places=15)
        left = run_both(src, {"a": 12, "b": 5, "c": 6, "d": 11})
        right = run_both(src, {"a": 12, "b": 6, "c": 5, "d": 11})
        self.assertAlmostEqual(left["p"], right["p"], places=15)
        self.assertGreater(left["p"], 0.0)
        self.assertLess(left["p"], 1.0)

    def test_chi_square_rejects_bad_tables(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        for inputs in (
            {"a": -1, "b": 1, "c": 1, "d": 1},
            {"a": 0, "b": 0, "c": 1, "d": 1},
            {"a": 1, "b": 1, "c": 0, "d": 0},
        ):
            with self.subTest(inputs=inputs):
                with self.assertRaises(NovaError):
                    run_both(src, inputs)


class BootstrapMedianTests(unittest.TestCase):
    def test_bootstrap_median_golden(self):
        src = """
module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0, 100.0]
  b: i32 = const 200
  seed: i32 = const 7
  alpha: f64 = const 0.1
  ci: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: b, seed: seed, alpha: alpha)
  out ci = ci
}
"""
        out = run_both(src)
        # Deterministic percentile bootstrap (seed=7, b=200, alpha=0.1, k=10).
        self.assertEqual(out["ci"], [1.0, 4.0])

    def test_bootstrap_median_deterministic_and_fail_closed(self):
        src = """
module m
graph main {
  input x: f64[]
  b: i32 = const 100
  seed: i32 = const 9
  alpha: f64 = const 0.2
  ci: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: b, seed: seed, alpha: alpha)
  out ci = ci
}
"""
        x = [9.0, 1.0, 5.0, 3.0, 7.0]
        first = run_both(src, {"x": x})
        second = run_both(src, {"x": x})
        self.assertEqual(first, second)
        self.assertLessEqual(first["ci"][0], first["ci"][1])
        with self.assertRaises(NovaError):
            run_both(src, {"x": []})
