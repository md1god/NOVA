"""NOVA-Science numeric slice: semantics, errors, oracles, determinism, differential, limits."""
import math
import random
import statistics
import unittest
from fractions import Fraction

from nova.core import Limits, NovaError, execute_module
from nova.numeric import SplitMix64, p_adjust_bh
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


def run(body, inputs=None, backend=execute_module, **kwargs):
    """Run a one-graph NOVA Text program; ``body`` is the text inside ``graph main { ... }``."""
    module = parse_text("module t\ngraph main {\n" + body + "\n}\n")
    return backend(module, None, None, inputs or {}, **kwargs)


def both(body, inputs=None, **kwargs):
    a = run(body, inputs, execute_module, **kwargs)
    b = run(body, inputs, execute_module_compiled, **kwargs)
    assert a == b, (a, b)
    return a


def fails(case, body, inputs=None, needle=""):
    for backend in (execute_module, execute_module_compiled):
        with case.assertRaises(NovaError) as ctx:
            run(body, inputs, backend)
        case.assertIn(needle, str(ctx.exception))


def stat1(op, x):
    return both(f"  input x: f64[]\n  v: f64 = {op}(array: x)\n  out v = v", {"x": x})["v"]


def exact_pearson(x, y):
    fx, fy = [Fraction(v) for v in x], [Fraction(v) for v in y]
    mx, my = sum(fx) / len(fx), sum(fy) / len(fy)
    sxy = sum((a - mx) * (b - my) for a, b in zip(fx, fy))
    sxx = sum((a - mx) ** 2 for a in fx)
    syy = sum((b - my) ** 2 for b in fy)
    # Square the ratio while it is still an exact Fraction; this avoids overflow in sxx * syy.
    squared = (sxy * sxy) / (sxx * syy)
    return math.copysign(math.sqrt(float(squared)), 1.0 if sxy >= 0 else -1.0)


class SplitMixVectors(unittest.TestCase):
    def test_seed_zero_reference_stream(self):
        rng = SplitMix64(0)
        self.assertEqual([rng.next_u64() for _ in range(3)],
                         [0xE220A8397B1DCDAF, 0x6E789E6AA1B965F4, 0x06C45D188009454F])

    def test_negative_seed_wraps_mod_2_64(self):
        self.assertEqual(SplitMix64(-1).state, 2**64 - 1)

    def test_below_is_unbiased_and_in_range(self):
        rng, counts = SplitMix64(5), [0] * 6
        for _ in range(60_000):
            counts[rng.below(6)] += 1
        self.assertTrue(all(9_000 < c < 11_000 for c in counts), counts)

    def test_shuffle_is_a_permutation(self):
        items = list(range(50))
        SplitMix64(9).shuffle(items)
        self.assertEqual(sorted(items), list(range(50)))
        self.assertNotEqual(items, list(range(50)))


class Scalars(unittest.TestCase):
    def test_arithmetic_and_compare(self):
        out = both("""
  a: f64 = const 0.1
  b: f64 = const 0.2
  s: f64 = core.f64.add(left: a, right: b)
  t: f64 = const 0.30000000000000004
  same: bool = core.f64.eq(left: s, right: t)
  r: f64 = core.f64.sqrt(value: t)
  n: f64 = core.f64.neg(value: a)
  m: f64 = core.f64.abs(value: n)
  i: i32 = const 7
  f: f64 = core.i32.to_f64(value: i)
  out s = s
  out same = same
  out r = r
  out m = m
  out f = f
""")
        self.assertEqual(out["s"], 0.1 + 0.2)
        self.assertTrue(out["same"])
        self.assertEqual(out["r"], math.sqrt(0.30000000000000004))
        self.assertEqual(out["m"], 0.1)
        self.assertEqual(out["f"], 7.0)

    def test_errors_are_never_nan_or_inf(self):
        big = "  a: f64 = const 1e308\n  b: f64 = const 10\n"
        fails(self, big + "  v: f64 = core.f64.mul(left: a, right: b)\n  out v = v", needle="not finite")
        fails(self, big + "  z: f64 = const 0\n  v: f64 = core.f64.div(left: a, right: z)\n  out v = v",
              needle="division by zero")
        fails(self, "  z: f64 = const 0\n  v: f64 = core.f64.div(left: z, right: z)\n  out v = v",
              needle="division by zero")
        fails(self, "  a: f64 = const -1\n  v: f64 = core.f64.sqrt(value: a)\n  out v = v",
              needle="negative")

    def test_inputs_reject_non_finite_and_bool(self):
        for bad in (float("nan"), float("inf"), True, "1", None):
            fails(self, "  input x: f64\n  out x = x", {"x": bad})
        self.assertEqual(both("  input x: f64\n  out x = x", {"x": 3}), {"x": 3.0})

    def test_assert(self):
        self.assertEqual(both("  c: bool = const true\n  v: bool = core.bool.assert(condition: c)\n  out v = v"),
                         {"v": True})
        fails(self, "  c: bool = const false\n  v: bool = core.bool.assert(condition: c)\n  out v = v",
              needle="assertion failed")


class Statistics(unittest.TestCase):
    def test_sum_is_exact_and_order_independent(self):
        data = [1e16, 1.0, -1e16, 1.0] * 3
        self.assertEqual(stat1("core.f64a.sum", data), 6.0)
        self.assertEqual(stat1("core.f64a.sum", list(reversed(data))), 6.0)
        naive = 0.0
        for value in data:
            naive += value
        self.assertNotEqual(naive, 6.0)  # plain left-to-right summation gets this wrong

    def test_mean_var_std_against_exact_oracles(self):
        rng = random.Random(3)
        for _ in range(25):
            data = [rng.uniform(-1e3, 1e3) for _ in range(rng.randint(2, 40))]
            self.assertAlmostEqual(stat1("core.f64a.mean", data), float(sum(map(Fraction, data)) / len(data)),
                                   delta=1e-9)
            self.assertAlmostEqual(stat1("core.f64a.var.sample", data), statistics.variance(data), delta=1e-6)
            self.assertAlmostEqual(stat1("core.f64a.std.sample", data), statistics.stdev(data), delta=1e-8)

    def test_extreme_scale_mean_and_variance_preserve_finite_results(self):
        self.assertEqual(stat1("core.f64a.mean", [1e308, 1e308]), 1e308)
        values = [-1e154, 1e154, -1e154, 1e154]
        exact = list(map(Fraction, values))
        exact_mean = sum(exact, Fraction()) / len(exact)
        exact_variance = sum(((value - exact_mean) ** 2 for value in exact), Fraction()) / (len(exact) - 1)
        actual = stat1("core.f64a.var.sample", values)
        self.assertAlmostEqual(actual, float(exact_variance), delta=float(exact_variance) * 1e-15)

    def test_mean_preserves_tiny_residual_after_intermediate_overflow(self):
        values = [1e308, 1e308, -1e308, -1e308, 1e-16]
        exact = sum((Fraction(value) for value in values), Fraction()) / len(values)
        self.assertEqual(stat1("core.f64a.mean", values), float(exact))

    def test_std_sample_remains_finite_when_variance_overflows_or_underflows(self):
        large = [-1e200, 1e200, -1e200, 1e200]
        expected_large = math.sqrt(4.0 / 3.0) * 1e200
        self.assertAlmostEqual(stat1("core.f64a.std.sample", large), expected_large, delta=expected_large * 1e-15)
        subnormal_variance = [0.0, 1e-160]
        expected_subnormal = 1e-160 / math.sqrt(2.0)
        self.assertAlmostEqual(stat1("core.f64a.std.sample", subnormal_variance), expected_subnormal,
                               delta=expected_subnormal * 1e-15)
        tiny = [0.0, 1e-200]
        expected_tiny = 1e-200 / math.sqrt(2.0)
        self.assertAlmostEqual(stat1("core.f64a.std.sample", tiny), expected_tiny, delta=expected_tiny * 1e-15)

    def test_cohens_d_remains_finite_outside_raw_variance_range(self):
        src = ("  input x: f64[]\n  input y: f64[]\n"
               "  d: f64 = core.stats.cohens_d(x: x, y: y)\n  out d = d")
        for scale in (1e200, 1e-200):
            x = [scale, 1.1 * scale, 0.9 * scale]
            y = [-scale, -1.1 * scale, -0.9 * scale]
            self.assertAlmostEqual(both(src, {"x": x, "y": y})["d"], 20.0, delta=1e-12)

    def test_mean_based_resampling_uses_overflow_resistant_means(self):
        src = """
  input x: f64[]
  input y: f64[]
  b: i32 = const 8
  seed: i32 = const 5
  alpha: f64 = const 0.05
  mean_ci: f64[] = core.stats.bootstrap_ci.mean(x: x, resamples: b, seed: seed, alpha: alpha)
  diff_ci: f64[] = core.stats.bootstrap_ci.mean_diff(x: x, y: y, resamples: b, seed: seed, alpha: alpha)
  p: f64 = core.stats.permutation_test.mean_diff(x: x, y: y, permutations: b, seed: seed)
  out mean_ci = mean_ci
  out diff_ci = diff_ci
  out p = p
"""
        result = both(src, {"x": [1e308, 1e308], "y": [1e308, 1e308]})
        self.assertEqual(result, {"mean_ci": [1e308, 1e308], "diff_ci": [0.0, 0.0], "p": 1.0})

    def test_min_max_len_get_append_dot(self):
        out = both("""
  input x: f64[]
  input y: f64[]
  lo: f64 = core.f64a.min(array: x)
  hi: f64 = core.f64a.max(array: x)
  n: i32 = core.f64a.len(array: x)
  i: i32 = const 1
  g: f64 = core.f64a.get(array: x, index: i)
  v: f64 = const 9.5
  ap: f64[] = core.f64a.append(array: x, value: v)
  d: f64 = core.f64a.dot(left: x, right: y)
  out lo = lo
  out hi = hi
  out n = n
  out g = g
  out ap = ap
  out d = d
""", {"x": [3, -1, 2], "y": [1, 2, 3]})
        self.assertEqual(out, {"lo": -1.0, "hi": 3.0, "n": 3, "g": -1.0, "ap": [3.0, -1.0, 2.0, 9.5], "d": 7.0})

    def test_array_errors(self):
        fails(self, "  input x: f64[]\n  v: f64 = core.f64a.mean(array: x)\n  out v = v", {"x": []},
              "at least 1")
        fails(self, "  input x: f64[]\n  v: f64 = core.f64a.var.sample(array: x)\n  out v = v", {"x": [1]},
              "at least 2")
        fails(self, "  input x: f64[]\n  i: i32 = const 3\n  v: f64 = core.f64a.get(array: x, index: i)\n"
                    "  out v = v", {"x": [1, 2, 3]}, "out of range")
        fails(self, "  input x: f64[]\n  v: f64 = core.f64a.min(array: x)\n  out v = v", {"x": []}, "at least 1")
        fails(self, "  input x: f64[]\n  input y: f64[]\n  v: f64 = core.f64a.dot(left: x, right: y)\n"
                    "  out v = v", {"x": [1], "y": [1, 2]}, "equal length")

    def test_pearson_against_exact_oracle_and_edge_cases(self):
        rng = random.Random(11)
        src = "  input x: f64[]\n  input y: f64[]\n  r: f64 = core.f64a.corr.pearson(x: x, y: y)\n  out r = r"
        for _ in range(25):
            n = rng.randint(3, 30)
            x = [rng.gauss(0, 5) for _ in range(n)]
            y = [a * 0.5 + rng.gauss(0, 3) for a in x]
            self.assertAlmostEqual(both(src, {"x": x, "y": y})["r"], exact_pearson(x, y), delta=1e-12)
        self.assertEqual(both(src, {"x": [1, 2, 3, 4], "y": [2, 4, 6, 8]})["r"], 1.0)
        self.assertEqual(both(src, {"x": [1, 2, 3, 4], "y": [8, 6, 4, 2]})["r"], -1.0)
        boundary_cases = (
            # Finite centered sums whose product overflows.
            ([0.0, 9e153, -9e153], [0.0, 9e153, -9e153], 1.0),
            ([0.0, 9e153, -9e153], [0.0, -9e153, 9e153], -1.0),
            # Squared terms underflow to zero before the scaling fallback.
            ([0.0, 1e-200, -1e-200], [0.0, 1e-200, -1e-200], 1.0),
            # A positive subnormal product is inaccurate too; it must also use scaling.
            ([0.0, 1e-109, -1e-109], [0.0, 1e-53, -1e-53], 1.0),
            ([0.0, 1e-200, -1e-200], [0.0, -1e-250, 1e-250], -1.0),
            # Individual squares overflow, with a non-trivial exact correlation.
            ([-1e154, 0.0, 1e154], [-1e154, 1e154, 0.0], 0.5),
        )
        for x, y, expected in boundary_cases:
            with self.subTest(x=x, y=y):
                self.assertAlmostEqual(both(src, {"x": x, "y": y})["r"], expected, places=14)
                self.assertAlmostEqual(expected, exact_pearson(x, y), places=14)
        fails(self, src, {"x": [1, 1, 1], "y": [1, 2, 3]}, "zero variance")
        fails(self, src, {"x": [1, 2], "y": [1, 2]}, "at least 3")
        fails(self, src, {"x": [1, 2, 3], "y": [1, 2]}, "equal length")

    def test_array_constants_in_text(self):
        out = both("  c: f64[] = const [1, 2.5, 3]\n  m: f64 = core.f64a.mean(array: c)\n  out m = m\n  out c = c")
        self.assertEqual(out, {"m": 2.1666666666666665, "c": [1.0, 2.5, 3.0]})
        fails(self, "  c: f64[] = const [1, true]\n  out c = c", needle="finite number")


class PValues(unittest.TestCase):
    def test_bonferroni_and_bh_known_example(self):
        p = [0.01, 0.04, 0.03, 0.005]
        src = "  input p: f64[]\n  a: f64[] = core.stats.p_adjust.{0}(p: p)\n  out a = a"
        self.assertEqual(both(src.format("bonferroni"), {"p": p})["a"], [0.04, 0.16, 0.12, 0.02])
        self.assertEqual(both(src.format("bh"), {"p": p})["a"], [0.02, 0.04, 0.04, 0.02])

    def test_bh_properties(self):
        rng = random.Random(8)
        for _ in range(50):
            p = [rng.random() ** 2 for _ in range(rng.randint(1, 30))]
            adj = list(p_adjust_bh(p, "t"))
            self.assertTrue(all(q >= v and q <= 1 for q, v in zip(adj, p)))
            order = sorted(range(len(p)), key=lambda i: p[i])
            self.assertEqual([adj[i] for i in order], sorted(adj[i] for i in order))  # monotone in p

    def test_invalid_p_values(self):
        for bad in ([0.5, 1.5], [-0.1], []):
            fails(self, "  input p: f64[]\n  a: f64[] = core.stats.p_adjust.bh(p: p)\n  out a = a", {"p": bad})


CORR = """  input x: f64[]
  input y: f64[]
  b: i32 = const {b}
  s: i32 = const {s}
  p: f64 = core.stats.permutation_test.corr(x: x, y: y, permutations: b, seed: s)
  out p = p"""
MEAN_DIFF = CORR.replace("corr(", "mean_diff(")


def reference_corr_p(x, y, b, seed):
    """Independent, deliberately naive re-implementation (own RNG code, own Pearson)."""
    state = [seed % 2**64]

    def nxt():
        state[0] = (state[0] + 0x9E3779B97F4A7C15) % 2**64
        z = state[0]
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) % 2**64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) % 2**64
        return z ^ (z >> 31)

    def below(n):
        lim = 2**64 - 2**64 % n
        while True:
            v = nxt()
            if v < lim:
                return v % n

    def r(a, c):
        ma, mc = math.fsum(a) / len(a), math.fsum(c) / len(c)
        num = math.fsum((u - ma) * (v - mc) for u, v in zip(a, c))
        return num / math.sqrt(math.fsum((u - ma) ** 2 for u in a) * math.fsum((v - mc) ** 2 for v in c))

    obs, perm, hits = abs(r(x, y)), list(y), 0
    for _ in range(b):
        for i in range(len(perm) - 1, 0, -1):
            j = below(i + 1)
            perm[i], perm[j] = perm[j], perm[i]
        if abs(r(x, perm)) >= obs * (1 - 1e-12):
            hits += 1
    return (1 + hits) / (b + 1)


class PermutationTests(unittest.TestCase):
    X = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    Y = [2.1, 1.9, 3.5, 3.9, 5.5, 5.1, 7.9, 7.2]

    def test_matches_independent_reference_exactly(self):
        for seed in (0, 1, 42, -7, 2**31 - 1):
            got = both(CORR.format(b=300, s=seed), {"x": self.X, "y": self.Y})["p"]
            self.assertEqual(got, reference_corr_p(self.X, self.Y, 300, seed))

    def test_deterministic_and_seed_dependent(self):
        inputs = {"x": self.X, "y": [3, 1, 4, 1, 5, 9, 2, 6]}
        first = both(CORR.format(b=200, s=5), inputs)
        self.assertEqual(first, both(CORR.format(b=200, s=5), inputs))
        self.assertTrue(len({both(CORR.format(b=200, s=s), inputs)["p"] for s in range(8)}) > 1)

    def test_strong_signal_gets_minimum_p(self):
        self.assertEqual(both(CORR.format(b=999, s=1), {"x": self.X, "y": self.X})["p"], 1 / 1000)
        self.assertEqual(both(CORR.format(b=999, s=1), {"x": self.X, "y": [-v for v in self.X]})["p"], 1 / 1000)

    def test_null_p_values_are_calibrated(self):
        rng, hits, trials = random.Random(2024), 0, 150
        for t in range(trials):
            x = [rng.gauss(0, 1) for _ in range(15)]
            y = [rng.gauss(0, 1) for _ in range(15)]
            hits += run(CORR.format(b=199, s=t), {"x": x, "y": y})["p"] <= 0.05
        self.assertTrue(0.01 <= hits / trials <= 0.11, hits / trials)  # nominal 5% (binomial 3-sigma band)

    def test_mean_diff(self):
        far = both(MEAN_DIFF.format(b=999, s=3), {"x": [10, 11, 12, 13, 14], "y": [1, 2, 3, 4, 5]})["p"]
        exact = 2 / 252  # exact permutation p: only 2 of C(10,5) labelings are as extreme
        self.assertAlmostEqual(far, exact, delta=0.01)
        same = both(MEAN_DIFF.format(b=199, s=3), {"x": [1, 2, 3, 4, 5], "y": [1, 2, 3, 4, 5]})["p"]
        self.assertEqual(same, 1.0)
        for bad in ({"x": [1], "y": [1, 2]}, {"x": [1, 2], "y": [1]}):
            fails(self, MEAN_DIFF.format(b=9, s=0), bad, "at least 2")

    def test_limits_and_arguments(self):
        inputs = {"x": self.X, "y": self.Y}
        fails(self, CORR.format(b=0, s=0), inputs, "permutations must be between")
        fails(self, CORR.format(b=-5, s=0), inputs, "permutations must be between")
        tight = Limits(max_permutations=50)
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(CORR.format(b=51, s=0), inputs, backend, limits=tight)
            self.assertIn("p", run(CORR.format(b=50, s=0), inputs, backend, limits=tight))
            with self.assertRaises(NovaError) as ctx:
                run(CORR.format(b=10, s=0), inputs, backend, limits=Limits(max_permutation_work=79))
            self.assertIn("work limit", str(ctx.exception))
            with self.assertRaises(NovaError) as ctx:
                run("  input x: f64[]\n  out x = x", {"x": [1.0] * 11}, backend, limits=Limits(max_array_length=10))
            self.assertIn("exceeds the limit", str(ctx.exception))

    def test_append_respects_array_limit(self):
        body = "  input x: f64[]\n  v: f64 = const 1\n  a: f64[] = core.f64a.append(array: x, value: v)\n  out a = a"
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(body, {"x": [1.0, 2.0]}, backend, limits=Limits(max_array_length=2))


class Validation(unittest.TestCase):
    def test_type_mismatches_are_rejected(self):
        for body in (
            "  a: i32 = const 1\n  b: f64 = const 1\n  v: f64 = core.f64.add(left: a, right: b)\n  out v = v",
            "  a: f64 = const 1\n  v: f64[] = core.f64a.append(array: a, value: a)\n  out v = v",
            "  a: f64 = const 1\n  v: i32 = core.f64.add(left: a, right: a)\n  out v = v",
        ):
            fails(self, body, needle="")

    def test_select_works_for_floats_and_arrays(self):
        out = both("  c: bool = const false\n  a: f64[] = const [1]\n  b: f64[] = const [2, 3]\n"
                   "  v: f64[] = core.bool.select(condition: c, if_true: a, if_false: b)\n  out v = v")
        self.assertEqual(out, {"v": [2.0, 3.0]})

    def test_oversized_array_constant_rejected_at_validation(self):
        module = parse_text("module t\ngraph main {\n  c: f64[] = const [1, 2, 3]\n  out c = c\n}\n")
        with self.assertRaises(NovaError):
            execute_module(module, limits=Limits(max_array_length=2))


if __name__ == "__main__":
    unittest.main()


class CliAndExample(unittest.TestCase):
    def test_cli_runs_example_with_float_and_array_inputs(self):
        import json
        import subprocess
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        base = [sys.executable, "-m", "nova.cli", str(root / "examples" / "permutation-test.nova"),
                "--input", "x=[1,2,3,4,5,6,7,8]", "--input", "y=[2.1,1.9,3.5,3.9,5.5,5.1,7.9,7.2]"]
        outputs = [json.loads(subprocess.run(base + extra, capture_output=True, text=True, check=True,
                                             env={"PYTHONPATH": str(root / "src"), "PATH": ""}).stdout)
                   for extra in ([], ["--backend", "python"])]
        self.assertEqual(outputs[0], outputs[1])
        self.assertAlmostEqual(outputs[0]["correlation"], 0.9548446134922635, places=12)
        bad = subprocess.run(base + ["--input", "z=nan"], capture_output=True, text=True,
                             env={"PYTHONPATH": str(root / "src"), "PATH": ""})
        self.assertEqual(bad.returncode, 2)


class RegisteredNumericOperationCoverageTests(unittest.TestCase):
    def test_f64_subtraction_and_all_comparisons(self):
        body = """
  input x: f64
  input y: f64
  difference: f64 = core.f64.sub(left: x, right: y)
  equal: bool = core.f64.eq(left: x, right: y)
  unequal: bool = core.f64.ne(left: x, right: y)
  less: bool = core.f64.lt(left: x, right: y)
  less_equal: bool = core.f64.le(left: x, right: y)
  greater: bool = core.f64.gt(left: x, right: y)
  greater_equal: bool = core.f64.ge(left: x, right: y)
  out difference = difference
  out equal = equal
  out unequal = unequal
  out less = less
  out less_equal = less_equal
  out greater = greater
  out greater_equal = greater_equal
"""
        cases = (
            ({"x": -1.5, "y": 2.25},
             {"difference": -3.75, "equal": False, "unequal": True,
              "less": True, "less_equal": True, "greater": False, "greater_equal": False}),
            ({"x": 0.5, "y": 0.5},
             {"difference": 0.0, "equal": True, "unequal": False,
              "less": False, "less_equal": True, "greater": False, "greater_equal": True}),
        )
        for inputs, expected in cases:
            with self.subTest(inputs=inputs):
                self.assertEqual(both(body, inputs), expected)

    def test_rank_spearman_and_standalone_spearman_permutation_graph_operations(self):
        body = """
  input x: f64[]
  input y: f64[]
  permutations: i32 = const 99
  seed: i32 = const 13
  rank_x: f64[] = core.f64a.rank(array: x)
  rank_y: f64[] = core.f64a.rank(array: y)
  rho: f64 = core.f64a.corr.spearman(x: x, y: y)
  p_spearman: f64 = core.stats.permutation_test.spearman(x: x, y: y, permutations: permutations, seed: seed)
  p_ranked: f64 = core.stats.permutation_test.corr(x: rank_x, y: rank_y, permutations: permutations, seed: seed)
  out rank_x = rank_x
  out rho = rho
  out p_spearman = p_spearman
  out p_ranked = p_ranked
"""
        inputs = {
            "x": [1, 2, 2, 4, 5, 6],
            "y": [1, 1, 3, 4, 4, 6],
        }
        result = both(body, inputs)
        self.assertEqual(result["p_spearman"], result["p_ranked"])
        self.assertEqual(result["rank_x"], [1.0, 2.5, 2.5, 4.0, 5.0, 6.0])
        self.assertTrue(-1.0 <= result["rho"] <= 1.0)

    def test_bootstrap_correlation_and_mean_difference_graph_operations(self):
        body = """
  input x: f64[]
  input y: f64[]
  resamples: i32 = const 60
  seed: i32 = const 0
  alpha: f64 = const 0.1
  corr_ci: f64[] = core.stats.bootstrap_ci.corr(x: x, y: y, resamples: resamples, seed: seed, alpha: alpha)
  diff_ci: f64[] = core.stats.bootstrap_ci.mean_diff(x: x, y: y, resamples: resamples, seed: seed, alpha: alpha)
  out corr_ci = corr_ci
  out diff_ci = diff_ci
"""
        inputs = {
            "x": [1, 2, 3, 4, 5, 6],
            "y": [2, 1, 4, 3, 6, 5],
        }
        result = both(body, inputs)
        self.assertEqual(result, both(body, inputs))
        for name in ("corr_ci", "diff_ci"):
            with self.subTest(interval=name):
                self.assertEqual(len(result[name]), 2)
                self.assertTrue(math.isfinite(result[name][0]))
                self.assertTrue(math.isfinite(result[name][1]))
                self.assertLessEqual(result[name][0], result[name][1])



class MatrixOperations(unittest.TestCase):
    def test_rectangular_transpose_and_matmul_match_both_python_backends(self):
        self.assertEqual(
            both("""  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 3
  out_matrix: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out out_matrix = out_matrix
""", {"matrix": [1, 2, 3, 4, 5, 6]}),
            {"out_matrix": [1.0, 4.0, 2.0, 5.0, 3.0, 6.0]},
        )
        self.assertEqual(
            both("""  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 3
  columns: i32 = const 2
  product: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out product = product
""", {"left": [1, 2, 3, 4, 5, 6], "right": [7, 8, 9, 10, 11, 12]}),
            {"product": [58.0, 64.0, 139.0, 154.0]},
        )

    def test_identity_zero_and_exact_fsum_accumulation(self):
        self.assertEqual(
            both("""  input matrix: f64[]
  identity: f64[] = const [1, 0, 0, 1]
  rows: i32 = const 2
  inner: i32 = const 2
  product: f64[] = core.f64m.matmul(left: matrix, right: identity, rows: rows, inner: inner, columns: inner)
  out product = product
""", {"matrix": [1e16, 1.0, -1e16, 2.0]}),
            {"product": [1e16, 1.0, -1e16, 2.0]},
        )
        self.assertEqual(
            both("""  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 2
  columns: i32 = const 2
  product: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out product = product
""", {"left": [0, 0, 0, 0], "right": [1, 2, 3, 4]}),
            {"product": [0.0, 0.0, 0.0, 0.0]},
        )

    def test_matrix_shape_dimensions_and_work_fail_closed(self):
        cases = [
            ("""  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
""", {"matrix": [1, 2, 3]}, "expected rows x columns"),
            ("""  input matrix: f64[]
  rows: i32 = const 0
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
""", {"matrix": []}, "positive i32"),
            ("""  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
""", {"left": [1, 2, 3], "right": [1, 2, 3, 4]}, "expected rows x inner"),
        ]
        for body, inputs, message in cases:
            with self.subTest(message=message):
                fails(self, body, inputs, needle=message)
        body = """  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
"""
        with self.assertRaises(NovaError) as ctx:
            run(body, {"matrix": [1, 2, 3, 4]}, execute_module,
                limits=Limits(max_matrix_work=3))
        self.assertIn("matrix-work limit", str(ctx.exception))

    def test_matrix_nonfinite_intermediate_fails_closed(self):
        body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 1
  inner: i32 = const 2
  columns: i32 = const 1
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        fails(self, body, {"left": [1e308, 1e308], "right": [10.0, -10.0]}, needle="not finite")
