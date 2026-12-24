import math
import random
import unittest

from nova.core import validate_module
from nova.errors import NovaError
from nova.numeric import corr_pearson, corr_spearman, rank_average
from nova.text import parse_text


def brute_ranks(x):
    return [sum(v < a for v in x) + (sum(v == a for v in x) + 1) / 2 for a in x]


class SpearmanTests(unittest.TestCase):
    def test_ranks_match_definition_with_ties(self):
        rnd = random.Random(4)
        for _ in range(50):
            x = [float(rnd.randint(0, 6)) for _ in range(rnd.randint(1, 15))]
            self.assertEqual(list(rank_average(x, "t")), brute_ranks(x))

    def test_monotone_transform_gives_one(self):
        x = [0.5, 1.5, 2.0, 7.0, 9.0]
        self.assertAlmostEqual(corr_spearman(x, [math.exp(v) for v in x], "t"), 1.0, places=15)
        self.assertAlmostEqual(corr_spearman(x, [-v ** 3 for v in x], "t"), -1.0, places=15)

    def test_agrees_with_pearson_on_ranks(self):
        x, y = [3.0, 1.0, 2.0, 2.0], [1.0, 4.0, 2.0, 2.0]
        self.assertEqual(corr_spearman(x, y, "t"),
                         corr_pearson(rank_average(x, "t"), rank_average(y, "t"), "t"))

    def test_errors(self):
        with self.assertRaises(NovaError):
            corr_spearman([1.0, 2.0], [1.0], "t")
        with self.assertRaises(NovaError):
            rank_average([], "t")

    def test_spearman_p_is_raw_for_adjusted_only(self):
        src = ("module m\ngraph main {\n  adjusted_only\n  input x: f64[]\n  input y: f64[]\n"
               "  b: i32 = const 9\n  s: i32 = const 1\n"
               "  p: f64 = core.stats.permutation_test.spearman(x: x, y: y, permutations: b, seed: s)\n"
               "  out p = p\n}\n")
        with self.assertRaisesRegex(NovaError, "unadjusted p-value"):
            validate_module(parse_text(src))


if __name__ == "__main__":
    unittest.main()


class ScanSpearmanTests(unittest.TestCase):
    def test_columns_match_single_tests(self):
        from nova.core import DEFAULT_LIMITS
        from nova.numeric import permutation_corr, scan_spearman_p, scan_spearman_r
        rnd = random.Random(6)
        n, k = 14, 3
        y = [rnd.randint(0, 5) + 0.0 for _ in range(n)]
        cols = [[rnd.randint(0, 5) + 0.0 for _ in range(n)] for _ in range(k)]
        flat = [cols[j][i] for i in range(n) for j in range(k)]
        self.assertEqual(list(scan_spearman_r(y, flat, k, "t")), [corr_spearman(c, y, "t") for c in cols])
        p = scan_spearman_p(y, flat, k, 49, 3, "t", DEFAULT_LIMITS)
        for j, c in enumerate(cols):
            self.assertEqual(p[j], permutation_corr(rank_average(c, "t"), rank_average(y, "t"),
                                                    49, 3 + j, "t", DEFAULT_LIMITS))

    def test_scan_p_is_raw_and_budgeted(self):
        from nova.core import Budget, execute_module
        with open("conformance/valid/scan-spearman-family.nova", encoding="utf-8") as stream:
            src = stream.read().replace(
                "module scansp\ngraph main {", "module scansp\ngraph main {\n  adjusted_only")
        src = src.replace("  out p = p\n", "")  # p stays internal; q is adjusted
        module = parse_text(src)
        import json
        with open("conformance/valid/scan-spearman-family.expected.json", encoding="utf-8") as stream:
            inputs = json.load(stream)["inputs"]
        execute_module(module, None, None, inputs)
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, inputs, budget=__import__("nova.core").core.Budget(max_work=500))
