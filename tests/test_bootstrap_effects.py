import json
import statistics
import unittest

from nova.core import DEFAULT_LIMITS
from nova.errors import NovaError
from nova.numeric import bootstrap_ci_corr, bootstrap_ci_mean_diff

M = (1 << 64) - 1


class _Rng:
    """Independent SplitMix64 + rejection sampling, written from the spec, not imported."""

    def __init__(self, seed):
        self.s = seed & M

    def below(self, n):
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            self.s = (self.s + 0x9E3779B97F4A7C15) & M
            z = self.s
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
            z ^= z >> 31
            if z < limit:
                return z % n


def ref_interval(stat, b, alpha):
    vals = sorted(stat() for _ in range(b))
    k = int(alpha / 2 * b)
    return vals[k], vals[b - 1 - k]


DATA = json.load(open("conformance/valid/bootstrap-effect-intervals.expected.json"))["inputs"]
X, Y = DATA["x"], DATA["y"]


class BootstrapEffects(unittest.TestCase):
    def test_corr_matches_independent_implementation(self):
        rng, n = _Rng(17), len(X)

        def stat():
            idx = [rng.below(n) for _ in range(n)]
            return statistics.correlation([X[i] for i in idx], [Y[i] for i in idx])

        lo, hi = ref_interval(stat, 300, 0.05)
        got = bootstrap_ci_corr(X, Y, 300, 17, 0.05, "t", DEFAULT_LIMITS)
        self.assertAlmostEqual(got[0], lo, places=12)
        self.assertAlmostEqual(got[1], hi, places=12)

    def test_mean_diff_matches_independent_implementation(self):
        rng, nx, ny = _Rng(5), len(X), len(Y)

        def stat():
            a = [X[rng.below(nx)] for _ in range(nx)]
            b = [Y[rng.below(ny)] for _ in range(ny)]
            return statistics.fmean(a) - statistics.fmean(b)

        lo, hi = ref_interval(stat, 300, 0.1)
        got = bootstrap_ci_mean_diff(X, Y, 300, 5, 0.1, "t", DEFAULT_LIMITS)
        self.assertAlmostEqual(got[0], lo, places=12)
        self.assertAlmostEqual(got[1], hi, places=12)

    def test_interval_contains_point_estimate_here(self):
        lo, hi = bootstrap_ci_corr(X, Y, 999, 1, 0.05, "t", DEFAULT_LIMITS)
        self.assertLess(lo, statistics.correlation(X, Y))
        self.assertGreater(hi, statistics.correlation(X, Y))

    def test_errors(self):
        for fn in (bootstrap_ci_corr, bootstrap_ci_mean_diff):
            with self.assertRaises(NovaError):
                fn(X, Y, 99, 1, 1.5, "t", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            bootstrap_ci_corr(X, Y[:-1], 99, 1, 0.05, "t", DEFAULT_LIMITS)
        with self.assertRaises(NovaError):
            bootstrap_ci_mean_diff([1.0], Y, 99, 1, 0.05, "t", DEFAULT_LIMITS)


if __name__ == "__main__":
    unittest.main()
