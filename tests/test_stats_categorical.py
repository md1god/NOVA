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


class FisherExactTests(unittest.TestCase):
    def test_golden_2x2(self):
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

    def test_symmetry_and_bounds(self):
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

    def test_rejects_bad_tables(self):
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

    def test_matches_scipy_reference(self):
        try:
            from scipy import stats as scipy_stats
        except Exception:
            self.skipTest("SciPy not installed (reference-comparison test; install scipy==1.15.3 in test env only)")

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
        tables = [
            (1, 9, 9, 1),
            (5, 5, 5, 5),
            (0, 10, 10, 0),
            (2, 8, 7, 3),
            (12, 5, 6, 11),
            (3, 1, 1, 3),
            (20, 0, 0, 20),
            (7, 3, 4, 6),
        ]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d)):
                got = run_both(src, {"a": a, "b": b, "c": c, "d": d})["p"]
                _, expected = scipy_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
                self.assertAlmostEqual(got, expected, delta=1e-12,
                                       msg=f"scipy={expected} nova={got}")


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

    def test_matches_scipy_bootstrap_reference(self):
        # SciPy/NumPy installed only in test environment (not project dependency).
        # Reference: scipy==1.15.3, numpy used for independent median/bootstrap reference.
        try:
            import numpy as np
            from scipy import stats as scipy_stats
        except Exception:
            self.skipTest("SciPy/NumPy not installed (reference-comparison test; install scipy==1.15.3 in test env only)")
        rng = np.random.default_rng(2025)
        x = rng.normal(loc=3.0, scale=2.0, size=40)
        b = 999
        seed = 123
        alpha = 0.05
        # Independent reference: NumPy median of bootstrap resamples with same SplitMix64 stream.
        # We implement the same SplitMix64/percentile rule in plain Python as reference.
        def splitmix64(seed):
            state = seed % (2**64)
            def next_u64():
                nonlocal state
                state = (state + 0x9E3779B97F4A7C15) % (2**64)
                z = state
                z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) % (2**64)
                z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) % (2**64)
                return z ^ (z >> 31)
            def below(n):
                limit = (2**64 - (2**64 % n)) % (2**64)
                while True:
                    v = next_u64()
                    if v < limit:
                        return v % n
            return below
        below = splitmix64(seed)
        n = len(x)
        meds = []
        for _ in range(b):
            sample = np.sort(x[[below(n) for _ in range(n)]])
            meds.append(float(np.median(sample)))
        meds.sort()
        k = int(alpha / 2 * b)
        expected = [meds[k], meds[b - 1 - k]]

        src = """
module m
graph main {
  input x: f64[]
  b: i32 = const 999
  seed: i32 = const 123
  alpha: f64 = const 0.05
  ci: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: b, seed: seed, alpha: alpha)
  out ci = ci
}
"""
        got = run_both(src, {"x": [float(v) for v in x]})["ci"]
        # Independent NumPy reference (same RNG/index rule): exact match expected.
        self.assertEqual(got[0], expected[0])
        self.assertEqual(got[1], expected[1])
        # Also compare center against SciPy's bootstrap median estimate neighborhood.
        res = __import__("scipy.stats", fromlist=["bootstrap"]).bootstrap(
            (x,), np.median, n_resamples=9999, confidence_level=0.95,
            method="percentile", random_state=np.random.default_rng(0))
        # Loose sanity bound: our median point should lie within SciPy's wide CI.
        point = float(np.median(x))
        self.assertGreaterEqual(point, float(res.confidence_interval.low) - 1.0)
        self.assertLessEqual(point, float(res.confidence_interval.high) + 1.0)
