import math
import random
import statistics
import unittest

from nova.core import Limits, NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

D = "module t\ngraph main {\n  input x: f64[]\n  input y: f64[]\n  d: f64 = core.stats.cohens_d(x: x, y: y)\n  out d = d\n}\n"
B = ("module t\ngraph main {\n  input x: f64[]\n  r: i32 = const {r}\n  s: i32 = const {s}\n  a: f64 = const {a}\n"
     "  ci: f64[] = core.stats.bootstrap_ci.mean(x: x, resamples: r, seed: s, alpha: a)\n  out ci = ci\n}\n")


def bsrc(r, s, a):
    return B.replace("{r}", str(r)).replace("{s}", str(s)).replace("{a}", str(a))


def run(src, inputs, **kw):
    module = parse_text(src)
    a, b = execute_module(module, None, None, inputs, **kw), execute_module_compiled(module, None, None, inputs, **kw)
    assert a == b
    return a


class Effects(unittest.TestCase):
    def test_cohens_d_matches_statistics_oracle(self):
        rng = random.Random(4)
        for _ in range(20):
            x = [rng.gauss(1, 2) for _ in range(rng.randint(2, 20))]
            y = [rng.gauss(0, 3) for _ in range(rng.randint(2, 20))]
            nx, ny = len(x), len(y)
            pooled = ((nx - 1) * statistics.variance(x) + (ny - 1) * statistics.variance(y)) / (nx + ny - 2)
            expected = (statistics.fmean(x) - statistics.fmean(y)) / math.sqrt(pooled)
            self.assertAlmostEqual(run(D, {"x": x, "y": y})["d"], expected, delta=1e-9)

    def test_cohens_d_avoids_weighted_variance_overflow(self):
        # Each sample variance is finite, but their weighted sum overflows binary64.
        x = [0.0, 1.4e154]
        y = [1.0e153, 1.5e154]
        result = run(D, {"x": x, "y": y})["d"]
        self.assertAlmostEqual(result, -0.1010152544552211, delta=1e-12)

    def test_cohens_d_errors(self):
        for inputs in ({"x": [1], "y": [1, 2]}, {"x": [2, 2], "y": [2, 2]}):
            with self.assertRaises(NovaError):
                execute_module(parse_text(D), None, None, inputs)

    def test_bootstrap_is_deterministic_ordered_and_covers_mean(self):
        x = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
        src = bsrc(999, 3, 0.05)
        lo, hi = run(src, {"x": x})["ci"]
        self.assertEqual(run(src, {"x": x})["ci"], [lo, hi])
        self.assertTrue(min(x) <= lo < 5.0 < hi <= max(x))
        wide = run(bsrc(999, 3, 0.01), {"x": x})["ci"]
        self.assertTrue(wide[0] <= lo and wide[1] >= hi)

    def test_bootstrap_coverage_is_roughly_nominal(self):
        rng, hits, trials = random.Random(9), 0, 120
        for t in range(trials):
            x = [rng.gauss(10, 2) for _ in range(30)]
            lo, hi = run(bsrc(199, t, 0.1), {"x": x})["ci"]
            hits += lo <= 10 <= hi
        self.assertTrue(0.80 <= hits / trials <= 0.97, hits / trials)  # nominal 90%

    def test_bootstrap_argument_checks(self):
        for r, a, kw in ((0, 0.05, {}), (10, 0.0, {}), (10, 1.0, {}), (51, 0.05, {"limits": Limits(max_permutations=50)})):
            with self.assertRaises(NovaError):
                execute_module(parse_text(bsrc(r, 1, a)), None, None, {"x": [1.0, 2.0, 3.0]}, **kw)


if __name__ == "__main__":
    unittest.main()
