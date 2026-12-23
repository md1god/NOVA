"""Seeded property tests: laws the array operations must satisfy on random data."""
import random
import unittest

from nova.core import execute_module
from nova.text import parse_text

UNARY = ("sum", "mean", "min", "max", "var.sample", "std.sample")


def run(op, x, y=None):
    args = "array: x" if y is None else "x: x, y: y"
    decl = " input x: f64[]\n" + ("" if y is None else " input y: f64[]\n")
    module = parse_text(f"module m\ngraph g {{\n{decl} r: f64 = core.f64a.{op}({args})\n out r = r\n}}\n")
    inputs = {"x": x} if y is None else {"x": x, "y": y}
    return execute_module(module, inputs=inputs)["r"]


def sample(rng):
    """Mixed magnitudes, so that order-dependent summation would show."""
    return [rng.uniform(-1, 1) * 10.0 ** rng.randint(-8, 8) for _ in range(rng.randint(3, 40))]


class ArrayLaws(unittest.TestCase):
    def test_order_does_not_change_the_result(self):
        rng = random.Random(1)
        for _ in range(200):
            x = sample(rng)
            shuffled = rng.sample(x, len(x))
            for op in UNARY:
                with self.subTest(op=op, x=x):
                    self.assertEqual(run(op, x), run(op, shuffled))

    def test_bounds(self):
        rng = random.Random(2)
        for _ in range(200):
            x = sample(rng)
            self.assertEqual(run("min", x), min(x))
            self.assertEqual(run("max", x), max(x))
            self.assertTrue(min(x) <= run("mean", x) <= max(x), x)
            self.assertGreaterEqual(run("var.sample", x), 0.0)

    def test_correlation_is_symmetric_and_bounded(self):
        rng = random.Random(3)
        for _ in range(200):
            x = sample(rng)
            y = [rng.uniform(-100, 100) for _ in x]
            for op in ("corr.pearson", "corr.spearman"):
                with self.subTest(op=op, x=x, y=y):
                    r = run(op, x, y)
                    self.assertEqual(r, run(op, y, x))
                    self.assertTrue(-1.0 <= r <= 1.0, r)


if __name__ == "__main__":
    unittest.main()
