import math
import random
import statistics
import unittest

from nova.core import Limits, NovaError, execute_module
from nova.numeric import bootstrap_ci_median
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

SRC = """module t
graph main {
  input x: f64[]
  input resamples: i32
  input seed: i32
  input alpha: f64
  ci: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: resamples, seed: seed, alpha: alpha)
  out ci = ci
}
"""

LIM = Limits()


def run_interp(src, inputs, **kw):
    return execute_module(parse_text(src), None, None, inputs, **kw)


def run_both(src, inputs, **kw):
    module = parse_text(src)
    a = execute_module(module, None, None, inputs, **kw)
    b = execute_module_compiled(module, None, None, inputs, **kw)
    assert a == b, (a, b)
    return a


def median_ref(values):
    # Independent reference median (sorted midpoint), overflow-safe.
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    lo, hi = s[mid - 1], s[mid]
    if lo == 0.0 and hi == 0.0:
        if math.copysign(1.0, lo) < 0.0 and math.copysign(1.0, hi) < 0.0:
            return -0.0
        return 0.0
    if lo == hi:
        return lo
    if (lo < 0.0) != (hi < 0.0):
        return (lo + hi) / 2.0
    return lo + (hi - lo) / 2.0


def bootstrap_median_ref(x, b, seed, alpha):
    # Independent reference: same SplitMix64 stream and percentile rule as contract.
    mask = (1 << 64) - 1

    class SM:
        def __init__(self, seed):
            self.state = seed & mask

        def next_u64(self):
            self.state = (self.state + 0x9E3779B97F4A7C15) & mask
            z = self.state
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
            return z ^ (z >> 31)

        def below(self, n):
            limit = (1 << 64) - ((1 << 64) % n)
            while True:
                v = self.next_u64()
                if v < limit:
                    return v % n

    if len(x) < 1:
        raise ValueError("empty")
    if not (0.0 < alpha < 1.0):
        raise ValueError("alpha")
    if b < 1:
        raise ValueError("b")
    rng = SM(seed)
    n = len(x)
    vals = []
    for _ in range(b):
        sample = [x[rng.below(n)] for _ in range(n)]
        vals.append(median_ref(sample))
    vals.sort()
    k = int(alpha / 2 * b)
    return [vals[k], vals[b - 1 - k]]


class MedianBootstrap(unittest.TestCase):
    def test_golden_vectors_deterministic(self):
        cases = [
            ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0], 99, 42, 0.05, [2.0, 7.0]),
            ([10.0, 20.0, 30.0], 9, 0, 0.2, [10.0, 30.0]),
            ([3.0, 1.0, 2.0, 2.0, 5.0, 4.0], 199, 7, 0.1, [1.5, 4.0]),
            ([5.0], 9, 123, 0.2, [5.0, 5.0]),
            ([-5.0, -1.0, 0.0, 1.0, 5.0], 99, 99, 0.05, [-5.0, 1.0]),
        ]
        for x, b, seed, alpha, expected in cases:
            with self.subTest(x=x, b=b, seed=seed, alpha=alpha):
                got = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
                self.assertEqual(got, expected)
                # determinism
                got2 = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
                self.assertEqual(got2, expected)

    def test_golden_matches_independent_reference(self):
        rng = random.Random(20261225)
        for _ in range(30):
            n = rng.randint(1, 25)
            x = [rng.uniform(-100, 100) for _ in range(n)]
            b = rng.randint(9, 99)
            seed = rng.randint(-1000, 1000)
            alpha = rng.choice([0.01, 0.05, 0.1, 0.2])
            expected = bootstrap_median_ref(x, b, seed, alpha)
            got = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
            self.assertEqual(got, expected)

    def test_even_n_overflow_safe_midpoint(self):
        # Direct numeric-path check: no overflow, exact midpoint.
        cases = [
            ([1e308, 1e308], [1e308, 1e308]),
            ([-1e308, -1e308], [-1e308, -1e308]),
            ([1e308, 1e308, 1e308, 1e308], [1e308, 1e308]),
            ([-1e308, -1e308, -1e308, -1e308], [-1e308, -1e308]),
        ]
        for x, expected in cases:
            with self.subTest(x=x):
                got = list(bootstrap_ci_median(x, 9, 0, 0.2, "t", LIM))
                self.assertEqual(got, expected)

        # Mixed signs: midpoint must not overflow and must be finite.
        got = list(bootstrap_ci_median([-1e308, 1e308], 9, 0, 0.2, "t", LIM))
        self.assertEqual(got, [0.0, 1e308])  # deterministic for this seed/contract
        self.assertTrue(all(math.isfinite(v) for v in got))
        # Direct single-resample case: seed 0 draws a mixed pair, midpoint must be 0.0.
        got_mid = list(bootstrap_ci_median([-1e308, 1e308], 1, 0, 0.2, "t", LIM))
        self.assertEqual(got_mid, [0.0, 0.0])
        # A broader randomized-style check stays finite.
        got2 = list(bootstrap_ci_median([-1e308, 1e308], 99, 42, 0.05, "t", LIM))
        self.assertTrue(all(math.isfinite(v) for v in got2))
        self.assertTrue(min(got2) >= -1e308 and max(got2) <= 1e308)

    def test_signed_zero_midpoint(self):
        neg_zero = -0.0
        pos_zero = 0.0
        # both negative zero -> negative zero
        got = list(bootstrap_ci_median([neg_zero, neg_zero], 9, 0, 0.2, "t", LIM))
        self.assertEqual(got, [-0.0, -0.0])
        self.assertTrue(math.copysign(1.0, got[0]) < 0)
        self.assertTrue(math.copysign(1.0, got[1]) < 0)
        # mixed signed zeros -> +0.0
        got2 = list(bootstrap_ci_median([neg_zero, pos_zero], 9, 0, 0.2, "t", LIM))
        self.assertEqual(got2[0], 0.0)
        self.assertEqual(got2[1], 0.0)
        self.assertTrue(math.copysign(1.0, got2[0]) > 0)
        self.assertTrue(math.copysign(1.0, got2[1]) > 0)

    def test_invalid_inputs(self):
        # empty
        with self.assertRaises(NovaError):
            run_interp(SRC, {"x": [], "resamples": 9, "seed": 0, "alpha": 0.1})
        # NaN / Inf rejected by numeric validation
        for bad in [float("nan"), float("inf"), float("-inf")]:
            with self.assertRaises(NovaError):
                run_interp(SRC, {"x": [1.0, bad, 2.0], "resamples": 9, "seed": 0, "alpha": 0.1})
        # bad alpha
        for alpha in [0.0, 1.0, -0.1, 1.5, float("nan"), float("inf")]:
            with self.assertRaises(NovaError):
                run_interp(SRC, {"x": [1.0, 2.0, 3.0], "resamples": 9, "seed": 0, "alpha": alpha})
        # bad resamples
        for r in [0, -1]:
            with self.assertRaises(NovaError):
                run_interp(SRC, {"x": [1.0, 2.0, 3.0], "resamples": r, "seed": 0, "alpha": 0.1})
        # work/limit
        with self.assertRaises(NovaError):
            execute_module(parse_text(SRC), None, None,
                           {"x": [1.0, 2.0, 3.0], "resamples": 51, "seed": 0, "alpha": 0.05},
                           limits=Limits(max_permutations=50))

    def test_seed_behavior_matches_existing_patterns(self):
        x = [3.0, 1.0, 4.0, 1.0, 5.0, 9.0]
        a = run_both(SRC, {"x": x, "resamples": 99, "seed": -1, "alpha": 0.1})["ci"]
        b = run_both(SRC, {"x": x, "resamples": 99, "seed": -1, "alpha": 0.1})["ci"]
        self.assertEqual(a, b)
        # Negative seed is accepted and masked by SplitMix64, same as existing bootstrap ops.
        direct_neg = list(bootstrap_ci_median(x, 99, -1, 0.1, "t", LIM))
        direct_masked = list(bootstrap_ci_median(x, 99, (-1) & ((1 << 64) - 1), 0.1, "t", LIM))
        self.assertEqual(direct_neg, direct_masked)
        self.assertEqual(a, direct_neg)

    def test_bounds_and_ordering_property(self):
        rng = random.Random(17)
        for _ in range(40):
            n = rng.randint(1, 30)
            x = [rng.gauss(0, 5) for _ in range(n)]
            b = rng.choice([9, 19, 99])
            seed = rng.randint(0, 10_000)
            alpha = 0.1
            lo, hi = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
            self.assertTrue(min(x) <= lo <= hi <= max(x))
            # deterministic
            lo2, hi2 = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
            self.assertEqual((lo, hi), (lo2, hi2))

    def test_n1_boundary(self):
        got = run_both(SRC, {"x": [42.0], "resamples": 99, "seed": 5, "alpha": 0.05})["ci"]
        self.assertEqual(got, [42.0, 42.0])

    def test_even_odd_and_ties(self):
        # odd
        got_odd = run_both(SRC, {"x": [9.0, 1.0, 5.0], "resamples": 9, "seed": 1, "alpha": 0.2})["ci"]
        self.assertEqual(got_odd, bootstrap_median_ref([9.0, 1.0, 5.0], 9, 1, 0.2))
        # even ties
        got_even = run_both(SRC, {"x": [1.0, 2.0, 2.0, 9.0], "resamples": 19, "seed": 2, "alpha": 0.1})["ci"]
        self.assertEqual(got_even, bootstrap_median_ref([1.0, 2.0, 2.0, 9.0], 19, 2, 0.1))

    def test_subnormal_underflow_adjacent_midpoint_behavior(self):
        # Subnormal/underflow-adjacent even-midpoint cases must be deterministic and
        # match the contract (safe midpoint), not merely "not crash".
        tiny = 5e-324          # minimum positive subnormal
        tiny2 = 1.5e-323       # 3 * min subnormal

        # Equal subnormals: midpoint is the same subnormal (no underflow collapse).
        got = list(bootstrap_ci_median([tiny, tiny], 9, 0, 0.2, "t", LIM))
        self.assertEqual(got, [tiny, tiny])
        got_neg = list(bootstrap_ci_median([-tiny, -tiny], 9, 0, 0.2, "t", LIM))
        self.assertEqual(got_neg, [-tiny, -tiny])
        self.assertTrue(math.copysign(1.0, got_neg[0]) < 0)
        self.assertTrue(math.copysign(1.0, got_neg[1]) < 0)

        # Adjacent/nearby subnormals: deterministic, within bounds, reference-equal.
        cases = [
            ([tiny, tiny2], 1, 0, 0.2, [1e-323, 1e-323]),
            ([tiny, tiny2], 1, 1, 0.2, [1.5e-323, 1.5e-323]),
            ([tiny, tiny2], 9, 0, 0.2, [1e-323, 1.5e-323]),
            ([0.0, tiny], 9, 0, 0.2, [0.0, tiny]),
            ([-1.5e-323, -tiny], 9, 0, 0.2, [-1e-323, -5e-324]),
            ([tiny, tiny2, 2e-323, 2.5e-323, 5e-324], 99, 7, 0.1, [5e-324, 2.5e-323]),
        ]
        for x, b, seed, alpha, expected in cases:
            with self.subTest(x=x, b=b, seed=seed):
                got_case = list(bootstrap_ci_median(x, b, seed, alpha, "t", LIM))
                self.assertEqual(got_case, expected)
                self.assertEqual(got_case, bootstrap_median_ref(x, b, seed, alpha))
                self.assertTrue(min(x) <= min(got_case))
                self.assertTrue(max(got_case) <= max(x))

        # Underflow-adjacent single-resample midpoint (0.0, tiny) is deterministic.
        # True midpoint is 2.5e-324; round-to-nearest-even representable is 0.0.
        got_under = list(bootstrap_ci_median([0.0, tiny], 1, 0, 0.2, "t", LIM))
        self.assertEqual(got_under, [0.0, 0.0])
        self.assertTrue(math.copysign(1.0, got_under[0]) > 0)

        # Mixed-sign subnormal midpoint is exact zero (+0.0).
        got_mix = list(bootstrap_ci_median([-tiny, tiny], 1, 0, 0.2, "t", LIM))
        self.assertEqual(got_mix, [0.0, 0.0])
        self.assertTrue(math.copysign(1.0, got_mix[0]) > 0)

    def test_boundary_reproducibility_across_backends(self):
        # Same boundary inputs must produce identical results on interpreter and compiled backends.
        tiny = 5e-324
        cases = [
            {"x": [1e308, 1e308], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [-1e308, -1e308], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [-1e308, 1e308], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [-0.0, -0.0], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [-0.0, 0.0], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [tiny, tiny], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [-tiny, tiny], "resamples": 9, "seed": 0, "alpha": 0.2},
            {"x": [tiny, 1.5e-323, 2.5e-323], "resamples": 19, "seed": 7, "alpha": 0.1},
        ]
        for inputs in cases:
            with self.subTest(inputs=inputs):
                module = parse_text(SRC)
                interp = execute_module(module, None, None, inputs)
                comp = execute_module_compiled(module, None, None, inputs)
                self.assertEqual(interp, comp)
                # also deterministic on repeated runs per backend
                interp2 = execute_module(module, None, None, inputs)
                comp2 = execute_module_compiled(module, None, None, inputs)
                self.assertEqual(interp, interp2)
                self.assertEqual(comp, comp2)
                # behavior/property assertions (not just "no crash")
                ci = interp["ci"]
                self.assertEqual(len(ci), 2)
                self.assertTrue(ci[0] <= ci[1])
                self.assertTrue(all(math.isfinite(v) for v in ci))
                if all(v == v and math.isfinite(v) for v in inputs["x"]):
                    self.assertTrue(min(inputs["x"]) <= ci[0])
                    self.assertTrue(ci[1] <= max(inputs["x"]))

    def test_matches_numpy_reference_when_available(self):
        # Optional independent reference check (numpy/scipy not a project dependency).
        try:
            import numpy as np
        except Exception:
            self.skipTest("numpy not installed (optional reference check)")
        rng = np.random.default_rng(2025)
        x = rng.normal(loc=3.0, scale=2.0, size=40).tolist()
        b = 199
        seed = 123
        alpha = 0.05
        got = run_both(SRC, {"x": x, "resamples": b, "seed": seed, "alpha": alpha})["ci"]
        ref = bootstrap_median_ref(x, b, seed, alpha)
        self.assertEqual(got, ref)
        # Also sanity-check median itself against numpy for a few samples
        for s in ([1.0, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0], [-5.0, 0.0, 7.0]):
            self.assertEqual(median_ref(s), float(np.median(np.array(s, dtype=float))))

        # If scipy is present, also compare a plain median statistic agreement (not bootstrap stream,
        # since scipy uses its own RNG). This is a light sanity reference only.
        try:
            from scipy import stats as scipy_stats  # noqa: F401
        except Exception:
            return
        # scipy available: confirm our median reference agrees with numpy median on random data
        xs = rng.normal(size=99).tolist()
        self.assertAlmostEqual(median_ref(xs), float(np.median(np.array(xs))), places=12)


if __name__ == "__main__":
    unittest.main()
