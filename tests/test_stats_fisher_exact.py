from __future__ import annotations

import math
import random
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


def _fisher_exact_reference(a: int, b: int, c: int, d: int) -> Fraction:
    """Independent exact reference (two-sided, probability <= observed)."""
    row1, row2, col1, n = a + b, c + d, a + c, a + b + c + d
    lo = max(0, col1 - row2)
    hi = min(row1, col1)

    def prob(x: int) -> Fraction:
        return Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), math.comb(n, col1))

    observed = prob(a)
    return sum((prob(x) for x in range(lo, hi + 1) if prob(x) <= observed), Fraction(0, 1))


SRC = """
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


class FisherExactTests(unittest.TestCase):
    def test_golden_vectors(self):
        # Exact two-sided p (probability <= observed), margins 10,10,10,10.
        cases = [
            ((1, 9, 9, 1), Fraction(101, 92378)),   # 0.001093333910671372...
            ((5, 5, 5, 5), Fraction(1, 1)),
            ((0, 10, 10, 0), Fraction(1, 92378)),   # 1/C(20,10) + 1/C(20,10) tail
            ((10, 0, 0, 10), Fraction(1, 92378)),
            ((2, 8, 7, 3), Fraction(293, 4199)),
        ]
        for (a, b, c, d), expected in cases:
            with self.subTest(table=(a, b, c, d)):
                got = run_both(SRC, {"a": a, "b": b, "c": c, "d": d})["p"]
                self.assertAlmostEqual(got, float(expected), places=15)
                # Independent exact reference must agree exactly as rational.
                self.assertEqual(_fisher_exact_reference(a, b, c, d), expected)

    def test_symmetry_and_bounds(self):
        tables = [
            (5, 5, 5, 5),
            (1, 9, 9, 1),
            (9, 1, 1, 9),
            (0, 10, 10, 0),
            (10, 0, 0, 10),
            (3, 1, 1, 3),
            (12, 5, 6, 11),
            (7, 0, 2, 9),
        ]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d)):
                p = run_both(SRC, {"a": a, "b": b, "c": c, "d": d})["p"]
                self.assertGreaterEqual(p, 0.0)
                self.assertLessEqual(p, 1.0)
                # transpose symmetry
                p_t = run_both(SRC, {"a": a, "b": c, "c": b, "d": d})["p"]
                self.assertAlmostEqual(p, p_t, places=15)
                # row-swap symmetry
                p_swap = run_both(SRC, {"a": c, "b": d, "c": a, "d": b})["p"]
                self.assertAlmostEqual(p, p_swap, places=15)

    def test_bad_tables(self):
        bad = [
            {"a": -1, "b": 1, "c": 1, "d": 1},      # negative
            {"a": 1, "b": -1, "c": 1, "d": 1},
            {"a": 0, "b": 0, "c": 1, "d": 1},       # zero row
            {"a": 1, "b": 1, "c": 0, "d": 0},       # zero row
            {"a": 0, "b": 1, "c": 0, "d": 1},       # zero column
            {"a": 1, "b": 0, "c": 1, "d": 0},       # zero column
            {"a": 2501, "b": 2500, "c": 2500, "d": 2500},  # total 10001 > 10000
        ]
        for inputs in bad:
            with self.subTest(inputs=inputs):
                with self.assertRaises(NovaError):
                    run_both(SRC, inputs)

    def test_total_limit_boundary(self):
        # total == 10000 is allowed (boundary)
        out = run_both(SRC, {"a": 2500, "b": 2500, "c": 2500, "d": 2500})
        self.assertGreaterEqual(out["p"], 0.0)
        self.assertLessEqual(out["p"], 1.0)

    def test_matches_scipy_reference(self):
        # SciPy installed only in test environment (not a project dependency).
        # Reference version note: scipy==1.15.3 (test env).
        try:
            from scipy import stats as scipy_stats
            import scipy
            scipy_version = scipy.__version__
        except Exception:
            self.skipTest("SciPy not installed (reference-comparison test; install scipy==1.15.3 in test env only)")

        # Record version note in assertion context (and ensure we actually ran).
        self.assertTrue(scipy_version)
        tables = [
            (1, 9, 9, 1),
            (5, 5, 5, 5),
            (0, 10, 10, 0),
            (2, 8, 7, 3),
            (12, 5, 6, 11),
            (3, 1, 1, 3),
            (20, 0, 0, 20),
            (7, 3, 4, 6),
            (40, 10, 15, 35),
        ]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d), scipy=scipy_version):
                got = run_both(SRC, {"a": a, "b": b, "c": c, "d": d})["p"]
                _, expected = scipy_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
                self.assertAlmostEqual(got, expected, delta=1e-12,
                                       msg=f"scipy={scipy_version} expected={expected} nova={got}")

    def test_randomized_small_tables_vs_exact_fraction_reference(self):
        rng = random.Random(20261225)
        for i in range(200):
            # Keep margins non-zero and totals small for speed.
            a = rng.randint(0, 12)
            b = rng.randint(0, 12)
            c = rng.randint(0, 12)
            d = rng.randint(0, 12)
            if (a + b) == 0 or (c + d) == 0 or (a + c) == 0 or (b + d) == 0:
                continue
            with self.subTest(i=i, table=(a, b, c, d)):
                got = run_both(SRC, {"a": a, "b": b, "c": c, "d": d})["p"]
                expected = _fisher_exact_reference(a, b, c, d)
                # Exact rational must round to the returned float.
                self.assertEqual(got, float(expected))
                self.assertGreaterEqual(got, 0.0)
                self.assertLessEqual(got, 1.0)
                # Also verify the two-sided <=observed convention directly.
                row1, row2, col1, n = a + b, c + d, a + c, a + b + c + d
                lo = max(0, col1 - row2)
                hi = min(row1, col1)

                def prob(x):
                    return Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), math.comb(n, col1))

                obs = prob(a)
                p2 = sum((prob(x) for x in range(lo, hi + 1) if prob(x) <= obs), Fraction(0, 1))
                self.assertEqual(expected, p2)

    def test_underflow_fails_closed(self):
        # C(1200,600) is ~10^359, so p = 1/C(1200,600) (and the two-sided sum
        # 2/C(1200,600)) underflows to float64 0.0, but the exact p is > 0.
        a, b, c, d = 600, 0, 0, 600
        exact = _fisher_exact_reference(a, b, c, d)
        self.assertGreater(exact, 0)
        self.assertEqual(float(exact), 0.0)  # confirms this is a real underflow case

        with self.assertRaises(NovaError) as ctx:
            run_both(SRC, {"a": a, "b": b, "c": c, "d": d})
        msg = str(ctx.exception)
        self.assertIn("underflow", msg.lower())
        self.assertIn("0.0", msg)

        # Normal case unaffected: small table still returns a finite non-zero p.
        small = run_both(SRC, {"a": 1, "b": 9, "c": 9, "d": 1})["p"]
        self.assertAlmostEqual(small, 0.001093333910671372, places=15)


if __name__ == "__main__":
    unittest.main()
