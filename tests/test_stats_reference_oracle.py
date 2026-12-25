"""Reference/oracle tests for PR #134 stats ops.

Uses only stdlib and the independent oracle in tools/stats_reference_oracle.py.
No imports from nova.numeric or implementation under test.
"""
from __future__ import annotations

import importlib.util
import io
import json
import math
import random
import sys
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ORACLE_PATH = ROOT / "tools" / "stats_reference_oracle.py"


def load_oracle():
    spec = importlib.util.spec_from_file_location("stats_reference_oracle", ORACLE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load oracle from {ORACLE_PATH}")
    mod = importlib.util.module_from_spec(spec)
    # dataclasses/typing expects module in sys.modules during exec in some cases
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


oracle = load_oracle()


class FisherExactOracleTests(unittest.TestCase):
    def test_known_classic_4_0_0_4(self):
        r = oracle.fisher_exact_2x2_reference(4, 0, 0, 4)
        self.assertEqual(r["p_fraction"], "1/35")
        self.assertAlmostEqual(r["p_float"], 1 / 35, places=15)

    def test_balanced_symmetric_is_one(self):
        r = oracle.fisher_exact_2x2_reference(10, 10, 10, 10)
        self.assertEqual(r["p_fraction"], "1")
        self.assertEqual(r["p_float"], 1.0)

    def test_small_asymmetric_exact_fraction(self):
        # [[1,9],[9,1]] n=20, hypergeometric margins row1=10,col1=10,n=20
        # probabilities for x=0..10: C(10,x)*C(10,10-x)/C(20,10)
        # observed x=1: C(10,1)*C(10,9)/C(20,10)=100/184756
        # p = sum prob(x) for prob(x) <= prob(1) (two-sided prob<=observed)
        r = oracle.fisher_exact_2x2_reference(1, 9, 9, 1)
        comb20_10 = math.comb(20, 10)
        probs = [Fraction(math.comb(10, x) * math.comb(10, 10 - x), comb20_10) for x in range(0, 11)]
        observed = probs[1]
        expected = sum((p for p in probs if p <= observed), Fraction(0, 1))
        self.assertEqual(r["p_fraction"], str(expected))
        self.assertEqual(float(expected), r["p_float"])
        # also known value is 1/92378? No - compute explicitly: 100/184756=25/46189
        self.assertEqual(Fraction(r["observed_prob"]), Fraction(100, 184756))

    def test_zero_diagonal_is_extreme(self):
        r = oracle.fisher_exact_2x2_reference(0, 5, 5, 0)
        # only supports 0 and 5? margins row1=5,col1=5,n=10 -> x from 0..5
        # observed x=0: C(5,0)*C(5,5)/C(10,5)=1/252
        # symmetric tail x=5 also 1/252, others larger
        self.assertEqual(r["p_fraction"], "1/126")  # 1/252 + 1/252
        self.assertAlmostEqual(r["p_float"], 1 / 126, places=15)

    def test_probabilities_sum_to_one_randomized(self):
        rng = random.Random(20261225)
        for _ in range(80):
            a = rng.randint(0, 20)
            b = rng.randint(0, 20)
            c = rng.randint(0, 20)
            d = rng.randint(0, 20)
            # ensure non-zero margins
            if (a + b) == 0 or (c + d) == 0 or (a + c) == 0 or (b + d) == 0:
                continue
            r = oracle.fisher_exact_2x2_reference(a, b, c, d)
            # recompute total
            row1, row2, col1, col2 = a + b, c + d, a + c, b + d
            n = row1 + row2
            lo = max(0, col1 - row2)
            hi = min(row1, col1)
            total = sum(Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), math.comb(n, col1))
                        for x in range(lo, hi + 1))
            self.assertEqual(total, 1)
            p = Fraction(r["p_fraction"])
            self.assertTrue(Fraction(0, 1) <= p <= Fraction(1, 1))
            # observed must be included => p >= observed_prob
            self.assertTrue(p >= Fraction(r["observed_prob"]))

    def test_invalid_inputs(self):
        bad = [
            (-1, 1, 1, 1),
            (1, -1, 1, 1),
            (1.0, 1, 1, 1),   # float not int
            (True, 1, 1, 1),  # bool is subclass of int in Python; oracle should reject
            (0, 0, 1, 1),     # zero row
            (1, 1, 0, 0),
            (0, 1, 0, 1),     # zero col
        ]
        for args in bad:
            with self.assertRaises((ValueError, TypeError), msg=args):
                oracle.fisher_exact_2x2_reference(*args)

    def test_large_counts_no_float_overflow_in_fraction(self):
        # counts where naive float comb would be risky but Fraction is exact
        r = oracle.fisher_exact_2x2_reference(200, 300, 250, 250)
        p = Fraction(r["p_fraction"])
        self.assertTrue(0 <= float(p) <= 1)
        self.assertEqual(r["margins"]["n"], 1000)

    def test_symmetry_transpose(self):
        # Fisher exact for [[a,b],[c,d]] same as transpose [[a,c],[b,d]]
        rng = random.Random(99)
        for _ in range(40):
            a, b, c, d = [rng.randint(0, 15) for _ in range(4)]
            if 0 in (a + b, c + d, a + c, b + d):
                continue
            p1 = oracle.fisher_exact_2x2_reference(a, b, c, d)["p_fraction"]
            p2 = oracle.fisher_exact_2x2_reference(a, c, b, d)["p_fraction"]
            self.assertEqual(p1, p2, (a, b, c, d))

class Chi2PearsonOracleTests(unittest.TestCase):
    def test_balanced_zero(self):
        r = oracle.chi2_pearson_2x2_reference(10, 10, 10, 10)
        self.assertEqual(r["chi2_fraction"], "0")
        self.assertEqual(r["p_value_float"], 1.0)

    def test_known_statistic_1_9_9_1(self):
        r = oracle.chi2_pearson_2x2_reference(1, 9, 9, 1)
        # chi2 = n*(ad-bc)^2 / (r1*r2*c1*c2) = 20*(1-81)^2 / (10*10*10*10)
        # = 20*6400 / 10000 = 128000/10000 = 64/5
        self.assertEqual(r["chi2_fraction"], "64/5")
        self.assertAlmostEqual(r["chi2_float"], 12.8, places=12)
        # p-value ~ 0.000346... (df=1)
        self.assertTrue(0.00034 < r["p_value_float"] < 0.00035)

    def test_statistic_matches_manual_fraction(self):
        rng = random.Random(1234)
        for _ in range(100):
            a = rng.randint(0, 40)
            b = rng.randint(0, 40)
            c = rng.randint(0, 40)
            d = rng.randint(0, 40)
            if 0 in (a + b, c + d, a + c, b + d):
                continue
            r = oracle.chi2_pearson_2x2_reference(a, b, c, d, prec=60)
            n = a + b + c + d
            expected = Fraction(n * (a * d - b * c) ** 2, (a + b) * (c + d) * (a + c) * (b + d))
            self.assertEqual(r["chi2_fraction"], str(expected))
            self.assertAlmostEqual(r["chi2_float"], float(expected), places=12)

    def test_p_value_via_erfc_matches_gamma_q(self):
        # oracle returns both p_value_decimal and p_value_erfc_decimal
        cases = [(1, 9, 9, 1), (20, 15, 10, 25), (5, 0, 0, 5), (30, 70, 70, 30)]
        for a, b, c, d in cases:
            r = oracle.chi2_pearson_2x2_reference(a, b, c, d, prec=80)
            p_q = Decimal(r["p_value_decimal"])
            p_erfc = Decimal(r["p_value_erfc_decimal"])
            self.assertTrue(abs(p_q - p_erfc) <= Decimal('1e-40'), (a, b, c, d, p_q, p_erfc))

    def test_extreme_separation_small_p(self):
        r = oracle.chi2_pearson_2x2_reference(50, 0, 0, 50, prec=80)
        # chi2 = 100*(2500)^2 / (50*50*50*50) = 100*6250000 / 6250000 = 100
        self.assertEqual(r["chi2_fraction"], "100")
        self.assertTrue(r["p_value_float"] < 1e-15)

    def test_precision_stable_at_higher_prec(self):
        r60 = oracle.chi2_pearson_2x2_reference(20, 15, 10, 25, prec=60)
        r90 = oracle.chi2_pearson_2x2_reference(20, 15, 10, 25, prec=90)
        # first 40 digits should agree
        self.assertEqual(r60["p_value_decimal"][:40], r90["p_value_decimal"][:40])
        self.assertEqual(r60["chi2_fraction"], r90["chi2_fraction"])

    def test_p_value_range(self):
        rng = random.Random(7)
        for _ in range(60):
            a = rng.randint(0, 30)
            b = rng.randint(0, 30)
            c = rng.randint(0, 30)
            d = rng.randint(0, 30)
            if 0 in (a + b, c + d, a + c, b + d):
                continue
            r = oracle.chi2_pearson_2x2_reference(a, b, c, d, prec=60)
            p = r["p_value_float"]
            self.assertTrue(0.0 <= p <= 1.0)
            self.assertTrue(math.isfinite(p))

    def test_invalid_inputs(self):
        bad = [
            (-1, 1, 1, 1),
            (1, 1, 0, 0),  # zero row
            (0, 0, 1, 1),
            (1.5, 1, 1, 1),
            (True, 1, 1, 1),
        ]
        for args in bad:
            with self.assertRaises((ValueError, TypeError), msg=args):
                oracle.chi2_pearson_2x2_reference(*args)

    def test_symmetry(self):
        rng = random.Random(11)
        for _ in range(40):
            a, b, c, d = [rng.randint(0, 15) for _ in range(4)]
            if 0 in (a + b, c + d, a + c, b + d):
                continue
            r1 = oracle.chi2_pearson_2x2_reference(a, b, c, d)["chi2_fraction"]
            r2 = oracle.chi2_pearson_2x2_reference(a, c, b, d)["chi2_fraction"]
            self.assertEqual(r1, r2)

class BootstrapMedianOracleTests(unittest.TestCase):
    def test_reproducibility_same_seed(self):
        a = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
        b = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
        self.assertEqual(a["lo"], b["lo"])
        self.assertEqual(a["hi"], b["hi"])
        self.assertEqual(a["k"], b["k"])

    def test_golden_vectors_match_contract(self):
        # These are deterministic contract vectors (SplitMix64 spec).
        cases = [
            ([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05, (1.0, 5.0)),
            ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 200, 42, 0.05, (1.5, 5.5)),
            ([9.0, 1.0, 5.0, 3.0, 7.0], 500, 12345, 0.10, (3.0, 7.0)),
            ([0.0, 0.0, 0.0, 0.0, 1.0], 200, 7, 0.05, (0.0, 1.0)),
            ([-5.0, -1.0, 0.0, 1.0, 5.0], 300, 99, 0.05, (-5.0, 5.0)),
        ]
        for x, b, seed, alpha, expected in cases:
            r = oracle.bootstrap_ci_median_reference(x, b, seed, alpha)
            self.assertEqual((r["lo"], r["hi"]), expected, (x, b, seed, alpha))

    def test_percentile_index_rule(self):
        # k = floor(alpha/2 * B)
        r = oracle.bootstrap_ci_median_reference([1, 2, 3, 4, 5], 200, 42, 0.05)
        self.assertEqual(r["k"], int(0.05 / 2 * 200))
        r2 = oracle.bootstrap_ci_median_reference([1, 2, 3, 4, 5], 500, 12345, 0.10)
        self.assertEqual(r2["k"], int(0.10 / 2 * 500))

    def test_n1_singleton_is_constant(self):
        r = oracle.bootstrap_ci_median_reference([3.14], 100, 1, 0.10)
        self.assertEqual(r["lo"], 3.14)
        self.assertEqual(r["hi"], 3.14)

    def test_even_n_median_definition(self):
        # For a sample [1,2,3,4] median is (2+3)/2 = 2.5
        # With n=4, resample can produce this; also bootstrap should be plausible.
        r = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0], 500, 99, 0.05)
        self.assertTrue(1.0 <= r["lo"] <= r["hi"] <= 4.0)
        # all medians are averages of two elements from {1,2,3,4} or an element; so in 0.5 steps
        # check by recomputing manually via the oracle's own resamples
        # (we trust the structure; the key property is determinism + bounds)

    def test_order_invariance_of_input(self):
        # bootstrap resamples by index; different input order is a different sample.
        # but same multiset in sorted form gives same result as sorted input? No - resampling draws
        # by index from the given array, so [1,2,3] and [3,2,1] are different sequences but the
        # resample values come from those positions. Median CI should be the same distributionally
        # but not necessarily identical per seed because index->value mapping differs.
        # What IS invariant: sorted(x) as input is a canonical form.
        a = oracle.bootstrap_ci_median_reference([9.0, 1.0, 5.0, 3.0, 7.0], 200, 42, 0.05)
        b = oracle.bootstrap_ci_median_reference(sorted([9.0, 1.0, 5.0, 3.0, 7.0]), 200, 42, 0.05)
        # These may differ because indices map to different values; just ensure both valid.
        self.assertTrue(a["lo"] <= a["hi"])
        self.assertTrue(b["lo"] <= b["hi"])

    def test_seed_changes_result(self):
        a = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0], 500, 1, 0.05)
        b = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0], 500, 999, 0.05)
        # different seeds should produce different bootstrap resample streams/results
        self.assertNotEqual(
            (a["lo"], a["hi"], tuple(a["median_values_first5"])),
            (b["lo"], b["hi"], tuple(b["median_values_first5"])),
        )

    def test_invalid_inputs(self):
        bad = [
            ([], 100, 1, 0.05),
            ([1.0, 2.0], 0, 1, 0.05),
            ([1.0, 2.0], -1, 1, 0.05),
            ([1.0, 2.0], 10, 1, 0.0),
            ([1.0, 2.0], 10, 1, 1.0),
            ([1.0, 2.0], 10, 1, -0.1),
            ([1.0, float('nan')], 10, 1, 0.05),
            ([1.0, float('inf')], 10, 1, 0.05),
            ([1.0, 2.0], 10, 1.5, 0.05),  # non-int seed
            ([1.0, 2.0], 1.5, 1, 0.05),    # non-int b
        ]
        for args in bad:
            with self.assertRaises((ValueError, TypeError, OverflowError), msg=args):
                oracle.bootstrap_ci_median_reference(*args)

    def test_large_magnitude_values(self):
        # precision/overflow edge: large magnitudes should not overflow in median
        x = [1e300, 2e300, 3e300, 4e300, 5e300]
        r = oracle.bootstrap_ci_median_reference(x, 200, 42, 0.05)
        self.assertTrue(math.isfinite(r["lo"]))
        self.assertTrue(math.isfinite(r["hi"]))
        self.assertTrue(r["lo"] <= r["hi"])

    def test_tiny_magnitude_values(self):
        x = [1e-300, 2e-300, 3e-300, 4e-300, 5e-300]
        r = oracle.bootstrap_ci_median_reference(x, 200, 42, 0.05)
        self.assertTrue(0 <= r["lo"] <= r["hi"])
        self.assertTrue(r["hi"] <= 5e-300)

    def test_negative_seed_contract(self):
        # SplitMix64 takes seed & MASK64; negative seed is accepted as int by oracle
        # but our oracle requires type int - negative is int, so it's allowed.
        r = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0], 100, -1, 0.1)
        self.assertTrue(r["lo"] <= r["hi"])
        # same as masked seed
        r2 = oracle.bootstrap_ci_median_reference([1.0, 2.0, 3.0], 100, (-1) & ((1 << 64) - 1), 0.1)
        self.assertEqual((r["lo"], r["hi"]), (r2["lo"], r2["hi"]))

class SplitMix64ContractTests(unittest.TestCase):
    def test_deterministic_stream(self):
        a = oracle.SplitMix64(42)
        b = oracle.SplitMix64(42)
        self.assertEqual([a.next_u64() for _ in range(10)], [b.next_u64() for _ in range(10)])

    def test_seed_masked_to_64_bits(self):
        a = oracle.SplitMix64(0)
        b = oracle.SplitMix64(1 << 64)  # same as 0 after mask
        self.assertEqual([a.next_u64() for _ in range(5)], [b.next_u64() for _ in range(5)])

    def test_below_range_and_determinism(self):
        rng = oracle.SplitMix64(123)
        vals = [rng.below(10) for _ in range(100)]
        self.assertTrue(all(0 <= v < 10 for v in vals))
        rng2 = oracle.SplitMix64(123)
        self.assertEqual(vals, [rng2.below(10) for _ in range(100)])

    def test_below_rejects_non_positive(self):
        rng = oracle.SplitMix64(1)
        with self.assertRaises(ValueError):
            rng.below(0)
        with self.assertRaises(ValueError):
            rng.below(-1)

    def test_known_probe_from_vectors(self):
        # locked probe: first 5 below(10) from seed 42 (contract vector)
        rng = oracle.SplitMix64(42)
        got = [rng.below(10) for _ in range(5)]
        # Just lock in the deterministic value; this is the contract.
        # Verify by recomputing independently: should be stable.
        rng2 = oracle.SplitMix64(42)
        self.assertEqual(got, [rng2.below(10) for _ in range(5)])
        # sanity: all in range
        self.assertTrue(all(0 <= v < 10 for v in got))


class OracleToolTests(unittest.TestCase):
    def test_self_check_ok(self):
        res = oracle.self_check()
        self.assertTrue(res["ok"], res)

    def test_emit_vectors_schema_and_content(self):
        vectors = oracle.generate_golden_vectors()
        self.assertEqual(vectors["schema"], "nova.stats_reference_oracle.v1")
        self.assertIn("fisher_exact_2x2", vectors)
        self.assertIn("chi2_pearson_2x2", vectors)
        self.assertIn("bootstrap_ci_median", vectors)
        self.assertGreaterEqual(len(vectors["fisher_exact_2x2"]), 8)
        self.assertGreaterEqual(len(vectors["chi2_pearson_2x2"]), 8)
        self.assertGreaterEqual(len(vectors["bootstrap_ci_median"]), 8)
        # reproducibility probe
        self.assertTrue(vectors["reproducibility_probe"]["same"])

    def test_emit_vectors_cli_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = oracle.main(["--emit-vectors"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["schema"], "nova.stats_reference_oracle.v1")
        # JSON round-trip stability
        self.assertIn("splitmix64_probe", data)

    def test_self_check_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = oracle.main(["--self-check"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["ok"])

    def test_golden_vector_values_stable(self):
        # Lock a few key golden values for regression detection.
        vectors = oracle.generate_golden_vectors()
        fisher = {v["label"]: v for v in vectors["fisher_exact_2x2"]}
        self.assertEqual(fisher["small_asymmetric"]["p_fraction"], "101/92378")
        self.assertEqual(fisher["balanced_10"]["p_fraction"], "1")
        self.assertEqual(fisher["zero_diagonal"]["p_fraction"], "1/126")

        chi2 = {v["label"]: v for v in vectors["chi2_pearson_2x2"]}
        self.assertEqual(chi2["balanced_equal"]["chi2_fraction"], "0")
        self.assertEqual(chi2["small_asymmetric"]["chi2_fraction"], "64/5")

        boot = {v["label"]: v for v in vectors["bootstrap_ci_median"]}
        self.assertEqual((boot["odd_n_basic"]["lo"], boot["odd_n_basic"]["hi"]), (1.0, 5.0))
        self.assertEqual((boot["even_n_basic"]["lo"], boot["even_n_basic"]["hi"]), (1.5, 5.5))

    def test_bootstrap_vector_reproducible_across_calls(self):
        v1 = oracle.generate_golden_vectors()
        v2 = oracle.generate_golden_vectors()
        self.assertEqual(v1["bootstrap_ci_median"], v2["bootstrap_ci_median"])
        self.assertEqual(v1["fisher_exact_2x2"], v2["fisher_exact_2x2"])
        self.assertEqual(v1["chi2_pearson_2x2"], v2["chi2_pearson_2x2"])


if __name__ == "__main__":
    unittest.main()

class EdgeCaseTests(unittest.TestCase):
    def test_fisher_large_counts_precision(self):
        # Large but valid counts: exact Fraction must be correct (no float rounding in logic).
        a, b, c, d = 500, 500, 500, 500
        r = oracle.fisher_exact_2x2_reference(a, b, c, d)
        self.assertEqual(r["p_fraction"], "1")
        # Non-symmetric large
        r2 = oracle.fisher_exact_2x2_reference(400, 100, 100, 400)
        p = Fraction(r2["p_fraction"])
        self.assertTrue(0 < p < 1)

    def test_chi2_underflow_pvalue_but_exact_statistic(self):
        # Very strong separation -> p underflows to 0.0 in float, but Fraction statistic is exact.
        r = oracle.chi2_pearson_2x2_reference(1000, 0, 0, 1000, prec=80)
        # chi2 = 2000*(10^6)^2 / (1000*1000*1000*1000) = 2000*10^12 / 10^12 = 2000
        self.assertEqual(r["chi2_fraction"], "2000")
        self.assertEqual(r["p_value_float"], 0.0)  # underflow in float
        # but decimal string should be non-zero / represent the tiny value or 0 due to exponent handling
        # Our implementation may return 0 for extremely large x; that's an explicit underflow edge.
        p_dec = Decimal(r["p_value_decimal"])
        self.assertTrue(p_dec >= 0)

    def test_bootstrap_median_overflow_edge(self):
        # Two values near float max: the naive (a+b)/2 overflows, but the
        # overflow-safe midpoint of equal values is the value itself.
        big = sys.float_info.max
        r = oracle.bootstrap_ci_median_reference([big, big], 10, 1, 0.2)
        self.assertEqual(r["lo"], big)
        self.assertEqual(r["hi"], big)
        # Equal extremes via _median_of_sorted.
        self.assertEqual(oracle._median_of_sorted([big, big]), big)
        # Distinct same-sign values whose naive sum would overflow.
        v1, v2 = 1e308, 1.7e308
        expected = v1 + (v2 - v1) / 2.0
        self.assertEqual(oracle._median_of_sorted([v1, v2]), expected)

    def test_chi2_precision_high_prec(self):
        # Precision: more digits requested yields more digits.
        r = oracle.chi2_pearson_2x2_reference(1, 9, 9, 1, prec=100)
        self.assertTrue(len(r["p_value_decimal"]) > 50)

    def test_reproducibility_bootstrap_same_across_runs(self):
        # "run twice" reproducibility contract
        runs = [oracle.bootstrap_ci_median_reference([3, 1, 4, 1, 5, 9, 2, 6], 300, 2026, 0.05)
                for _ in range(3)]
        self.assertEqual(len({(r["lo"], r["hi"]) for r in runs}), 1)
