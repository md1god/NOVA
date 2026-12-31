"""Seeded property tests: laws the numeric operations must satisfy on random data."""
import math
import random
import unittest

from nova.core import execute_module
from nova.errors import NovaError
from nova.numeric import NUM_OPS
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


_MODULES = {}


def call_op(op, *args):
    """Execute one operation through the graph interpreter with typed inputs."""
    module = _MODULES.get(op)
    if module is None:
        names, types, result_type = NUM_OPS[op]
        nodes = [
            {"id": name, "op": "core.input", "version": 1, "inputs": {},
             "outputs": {"value": value_type}, "attributes": {}}
            for name, value_type in zip(names, types)
        ]
        nodes.append({
            "id": "result", "op": op, "version": 1,
            "inputs": {name: f"{name}.value" for name in names},
            "outputs": {"value": result_type}, "attributes": {},
        })
        module = {
            "format": "nova.graph/0.1", "module": f"property-{op}",
            "graphs": [{"name": "main", "nodes": nodes,
                        "outputs": {"r": "result.value"}}],
        }
        _MODULES[op] = module
    names = NUM_OPS[op][0]
    return execute_module(module, inputs=dict(zip(names, args)))["r"]


def assert_close(test, left, right, rel=1e-12, abs_tol=1e-12):
    test.assertTrue(math.isclose(left, right, rel_tol=rel, abs_tol=abs_tol),
                    f"{left!r} != {right!r}")


def _moderate(rng, low=-1000.0, high=1000.0):
    value = rng.uniform(low, high)
    return value if abs(value) > 1e-6 else value + 1.25


class ScalarNumericLaws(unittest.TestCase):
    def test_i32_to_f64_is_exact_and_monotone(self):
        rng = random.Random(101)
        previous = None
        for value in sorted(rng.randint(-(2**31), 2**31 - 1) for _ in range(100)):
            got = call_op("core.i32.to_f64", value)
            self.assertEqual(got, float(value))
            self.assertTrue(math.isfinite(got))
            if previous is not None:
                self.assertLessEqual(previous, got)
            previous = got

    def test_float_arithmetic_algebraic_laws(self):
        rng = random.Random(102)
        for _ in range(80):
            a, b = _moderate(rng), _moderate(rng)
            self.assertEqual(call_op("core.f64.add", a, b), call_op("core.f64.add", b, a))
            self.assertEqual(call_op("core.f64.add", a, 0.0), a)
            self.assertEqual(call_op("core.f64.sub", a, b),
                             -call_op("core.f64.sub", b, a))
            self.assertEqual(call_op("core.f64.sub", a, a), 0.0)
            self.assertEqual(call_op("core.f64.mul", a, b), call_op("core.f64.mul", b, a))
            self.assertEqual(call_op("core.f64.mul", a, 1.0), a)
            self.assertEqual(call_op("core.f64.div", a, a), 1.0)
            q = call_op("core.f64.div", a, b)
            self.assertEqual(call_op("core.f64.div", -a, b), -q)
            self.assertEqual(call_op("core.f64.div", -a, -b), q)

    def test_float_neg_abs_sqrt_laws(self):
        rng = random.Random(103)
        self.assertEqual(call_op("core.f64.neg", 0.0), 0.0)
        self.assertEqual(math.copysign(1.0, call_op("core.f64.neg", 0.0)), -1.0)
        for _ in range(80):
            value = _moderate(rng)
            self.assertEqual(call_op("core.f64.neg", call_op("core.f64.neg", value)), value)
            absolute = call_op("core.f64.abs", value)
            self.assertGreaterEqual(absolute, 0.0)
            self.assertEqual(absolute, call_op("core.f64.abs", -value))
            self.assertGreaterEqual(absolute, value)
            positive = abs(value)
            root = call_op("core.f64.sqrt", positive)
            self.assertGreaterEqual(root, 0.0)
            assert_close(self, root * root, positive)
            self.assertEqual(root, math.sqrt(positive))
        previous = -1.0
        for positive in sorted(rng.uniform(0.0, 1e6) for _ in range(80)):
            root = call_op("core.f64.sqrt", positive)
            self.assertGreaterEqual(root, previous)
            previous = root

    def test_float_comparisons_are_dual_and_symmetric(self):
        rng = random.Random(104)
        for index in range(100):
            a = _moderate(rng)
            b = a if index % 10 == 0 else _moderate(rng)
            got = {op: call_op(f"core.f64.{op}", a, b)
                   for op in ("eq", "ne", "lt", "le", "gt", "ge")}
            self.assertEqual(got["eq"], a == b)
            self.assertEqual(got["ne"], a != b)
            self.assertEqual(got["lt"], a < b)
            self.assertEqual(got["le"], a <= b)
            self.assertEqual(got["gt"], a > b)
            self.assertEqual(got["ge"], a >= b)
            self.assertEqual(got["eq"], call_op("core.f64.eq", b, a))
            self.assertEqual(got["ne"], not got["eq"])
            self.assertEqual(got["le"], not got["gt"])
            self.assertEqual(got["lt"], not got["ge"])
            self.assertEqual(got["ge"], not got["lt"])
            self.assertEqual(got["gt"], not got["le"])
            self.assertEqual(got["lt"], call_op("core.f64.gt", b, a))
            self.assertEqual(got["le"], call_op("core.f64.ge", b, a))


class ArrayNumericLaws(unittest.TestCase):
    def test_len_get_and_append(self):
        rng = random.Random(105)
        for _ in range(80):
            n = rng.randint(1, 30)
            x = [_moderate(rng) for _ in range(n)]
            self.assertEqual(call_op("core.f64a.len", x), n)
            for index in range(n):
                self.assertEqual(call_op("core.f64a.get", x, index), x[index])
            value = _moderate(rng)
            appended = call_op("core.f64a.append", x, value)
            self.assertEqual(appended, x + [value])
            self.assertEqual(len(appended), n + 1)

    def test_summary_statistics_laws(self):
        rng = random.Random(106)
        for _ in range(60):
            n = rng.randint(3, 20)
            x = [rng.uniform(-1, 1) * 10.0 ** rng.randint(-6, 6) for _ in range(n)]
            shuffled = rng.sample(x, len(x))
            total = call_op("core.f64a.sum", x)
            self.assertEqual(total, call_op("core.f64a.sum", shuffled))
            assert_close(self, total, call_op("core.f64a.sum", [2.0 * v for v in x]) / 2.0)
            mean = call_op("core.f64a.mean", x)
            self.assertEqual(mean, call_op("core.f64a.mean", shuffled))
            self.assertTrue(min(x) <= mean <= max(x))
            assert_close(self, mean, total / n)
            assert_close(self, call_op("core.f64a.mean", [2.0 * v for v in x]), 2.0 * mean)
            self.assertEqual(call_op("core.f64a.min", x), min(x))
            self.assertEqual(call_op("core.f64a.max", x), max(x))
            self.assertEqual(call_op("core.f64a.min", shuffled), min(x))
            self.assertEqual(call_op("core.f64a.max", shuffled), max(x))
            variance = call_op("core.f64a.var.sample", x)
            std = call_op("core.f64a.std.sample", x)
            self.assertEqual(variance, call_op("core.f64a.var.sample", shuffled))
            self.assertEqual(std, call_op("core.f64a.std.sample", shuffled))
            self.assertGreaterEqual(variance, 0.0)
            self.assertGreaterEqual(std, 0.0)
            assert_close(self, std * std, variance, rel=1e-9, abs_tol=1e-18)
            assert_close(self, call_op("core.f64a.var.sample", [2.0 * v for v in x]), 4.0 * variance)
            assert_close(self, call_op("core.f64a.var.sample", [v + 2.5 for v in x]), variance,
                         rel=1e-9, abs_tol=1e-12)
            constant = [rng.uniform(-10, 10)] * n
            assert_close(self, call_op("core.f64a.mean", constant), constant[0])
            self.assertAlmostEqual(call_op("core.f64a.var.sample", constant), 0.0, places=12)
            self.assertAlmostEqual(call_op("core.f64a.std.sample", constant), 0.0, places=12)
            self.assertLess(abs(call_op("core.f64a.var.sample", constant)), 1e-24)

    def test_dot_product_laws(self):
        rng = random.Random(107)
        for _ in range(60):
            n = rng.randint(3, 20)
            x = [_moderate(rng, -100.0, 100.0) for _ in range(n)]
            y = [_moderate(rng, -100.0, 100.0) for _ in range(n)]
            dot = call_op("core.f64a.dot", x, y)
            self.assertEqual(dot, call_op("core.f64a.dot", y, x))
            assert_close(self, dot, math.fsum(a * b for a, b in zip(x, y)))
            self.assertGreaterEqual(call_op("core.f64a.dot", x, x), 0.0)
            assert_close(self, call_op("core.f64a.dot", [2.0 * v for v in x], y), 2.0 * dot)
            self.assertEqual(call_op("core.f64a.dot", [0.0] * n, y), 0.0)

    def test_pearson_correlation_laws(self):
        rng = random.Random(108)
        for _ in range(50):
            n = rng.randint(4, 20)
            x = [_moderate(rng, -100.0, 100.0) for _ in range(n)]
            y = [_moderate(rng, -100.0, 100.0) for _ in range(n)]
            r = call_op("core.f64a.corr.pearson", x, y)
            self.assertTrue(-1.0 <= r <= 1.0)
            assert_close(self, r, call_op("core.f64a.corr.pearson", y, x))
            order = list(range(n))
            rng.shuffle(order)
            assert_close(self, r, call_op("core.f64a.corr.pearson",
                                          [x[i] for i in order], [y[i] for i in order]))
            assert_close(self, r, call_op("core.f64a.corr.pearson",
                                          [2.0 * v + 1.0 for v in x], [3.0 * v - 2.0 for v in y]))
            assert_close(self, call_op("core.f64a.corr.pearson", [-v for v in x], y), -r)

    def test_rank_and_spearman_laws(self):
        rng = random.Random(114)
        self.assertEqual(call_op("core.f64a.rank", [1.0, 2.0, 2.0, 4.0]),
                         [1.0, 2.5, 2.5, 4.0])
        for _ in range(50):
            n = rng.randint(3, 16)
            x = [float(rng.randint(-4, 4)) for _ in range(n)]
            if len(set(x)) == 1:
                x[0], x[1] = 0.0, 1.0
            ranks = call_op("core.f64a.rank", x)
            self.assertEqual(len(ranks), n)
            assert_close(self, sum(ranks), n * (n + 1) / 2.0)
            for i in range(n):
                self.assertTrue(1.0 <= ranks[i] <= n)
                for j in range(i + 1, n):
                    if x[i] < x[j]:
                        self.assertLess(ranks[i], ranks[j])
                    elif x[i] == x[j]:
                        self.assertEqual(ranks[i], ranks[j])
                    else:
                        self.assertGreater(ranks[i], ranks[j])
            y = [float(rng.randint(-4, 4)) for _ in range(n)]
            if len(set(y)) == 1:
                y[0], y[1] = 0.0, 1.0
            rho = call_op("core.f64a.corr.spearman", x, y)
            self.assertTrue(-1.0 <= rho <= 1.0)
            assert_close(self, rho, call_op("core.f64a.corr.spearman", y, x))
            assert_close(self, rho, call_op("core.f64a.corr.pearson", ranks,
                                            call_op("core.f64a.rank", y)))
            assert_close(self, rho, call_op("core.f64a.corr.spearman",
                                            [3.0 * v + 1.0 for v in x], [5.0 * v - 2.0 for v in y]))


class StatisticalOperationLaws(unittest.TestCase):
    def test_bool_assert_laws(self):
        self.assertIs(call_op("core.bool.assert", True), True)
        with self.assertRaises(NovaError):
            call_op("core.bool.assert", False)

    def test_permutation_tests_laws(self):
        rng = random.Random(109)
        b, alpha = 29, 1.0 / 30.0
        for _ in range(5):
            x = [_moderate(rng, -20.0, 20.0) for _ in range(9)]
            y = [_moderate(rng, -20.0, 20.0) for _ in range(9)]
            for op in ("core.stats.permutation_test.corr", "core.stats.permutation_test.mean_diff"):
                with self.subTest(op=op):
                    p = call_op(op, x, y, b, 44)
                    self.assertTrue(alpha <= p <= 1.0)
                    assert_close(self, p * (b + 1), round(p * (b + 1)), rel=0, abs_tol=1e-12)
                    self.assertEqual(p, call_op(op, x, y, b, 44))
            corr = call_op("core.stats.permutation_test.corr", x, y, b, 44)
            order = list(range(len(x)))
            rng.shuffle(order)
            relabeled = call_op("core.stats.permutation_test.corr",
                                [x[i] for i in order], [y[i] for i in order], b, 44)
            self.assertTrue(alpha <= relabeled <= 1.0)
            self.assertEqual(relabeled, call_op("core.stats.permutation_test.corr",
                                                [x[i] for i in order], [y[i] for i in order], b, 44))
            self.assertEqual(corr, call_op("core.stats.permutation_test.corr", x, y, b, 44))
            diff = call_op("core.stats.permutation_test.mean_diff", x, y, b, 44)
            self.assertEqual(diff, call_op("core.stats.permutation_test.mean_diff",
                                           [2.0 * v for v in x], [2.0 * v for v in y], b, 44))

    def test_cohens_d_laws(self):
        rng = random.Random(110)
        for _ in range(40):
            x = [_moderate(rng, -50.0, 50.0) for _ in range(rng.randint(4, 12))]
            y = [_moderate(rng, -50.0, 50.0) for _ in range(rng.randint(4, 12))]
            d = call_op("core.stats.cohens_d", x, y)
            assert_close(self, d, -call_op("core.stats.cohens_d", y, x), rel=1e-13)
            assert_close(self, d, -call_op("core.stats.cohens_d",
                                           [-v for v in x], [-v for v in y]), rel=1e-13)
            assert_close(self, d, call_op("core.stats.cohens_d",
                                          [3.0 * v for v in x], [3.0 * v for v in y]), rel=1e-12)
            assert_close(self, d, call_op("core.stats.cohens_d",
                                          [v + 2.5 for v in x], [v + 2.5 for v in y]),
                         rel=1e-10, abs_tol=1e-10)

    def test_bootstrap_interval_laws(self):
        rng = random.Random(111)
        b, alpha = 29, 0.05
        for _ in range(6):
            x = [_moderate(rng, -20.0, 20.0) for _ in range(8)]
            y = [_moderate(rng, -20.0, 20.0) for _ in range(8)]
            mean_ci = call_op("core.stats.bootstrap_ci.mean", x, b, 77, alpha)
            self.assertEqual(len(mean_ci), 2)
            self.assertLessEqual(mean_ci[0], mean_ci[1])
            self.assertEqual(mean_ci, call_op("core.stats.bootstrap_ci.mean", x, b, 77, alpha))
            self.assertGreaterEqual(mean_ci[0], min(x) - 1e-12)
            self.assertLessEqual(mean_ci[1], max(x) + 1e-12)
            scaled = call_op("core.stats.bootstrap_ci.mean", [2.0 * v for v in x], b, 77, alpha)
            assert_close(self, scaled[0], 2.0 * mean_ci[0])
            assert_close(self, scaled[1], 2.0 * mean_ci[1])

            corr_ci = call_op("core.stats.bootstrap_ci.corr", x, y, b, 78, alpha)
            self.assertEqual(len(corr_ci), 2)
            self.assertTrue(-1.0 <= corr_ci[0] <= corr_ci[1] <= 1.0)
            self.assertEqual(corr_ci, call_op("core.stats.bootstrap_ci.corr", x, y, b, 78, alpha))
            flipped = call_op("core.stats.bootstrap_ci.corr", [-v for v in x], y, b, 78, alpha)
            assert_close(self, flipped[0], -corr_ci[1])
            assert_close(self, flipped[1], -corr_ci[0])

            diff_ci = call_op("core.stats.bootstrap_ci.mean_diff", x, y, b, 79, alpha)
            self.assertEqual(len(diff_ci), 2)
            self.assertLessEqual(diff_ci[0], diff_ci[1])
            self.assertEqual(diff_ci, call_op("core.stats.bootstrap_ci.mean_diff", x, y, b, 79, alpha))
            self.assertGreaterEqual(diff_ci[0], min(x) - max(y) - 1e-12)
            self.assertLessEqual(diff_ci[1], max(x) - min(y) + 1e-12)
            scaled_diff = call_op("core.stats.bootstrap_ci.mean_diff",
                                  [2.0 * v for v in x], [2.0 * v for v in y], b, 79, alpha)
            assert_close(self, scaled_diff[0], 2.0 * diff_ci[0])
            assert_close(self, scaled_diff[1], 2.0 * diff_ci[1])

    def test_p_adjustment_laws(self):
        rng = random.Random(112)
        for _ in range(60):
            n = rng.randint(1, 15)
            p = [rng.uniform(0.0, 1.0) for _ in range(n)]
            bonferroni = call_op("core.stats.p_adjust.bonferroni", p)
            bh = call_op("core.stats.p_adjust.bh", p)
            self.assertEqual(len(bonferroni), n)
            self.assertEqual(len(bh), n)
            for raw, corrected, adjusted in zip(p, bonferroni, bh):
                assert_close(self, corrected, min(1.0, raw * n))
                self.assertTrue(0.0 <= adjusted <= 1.0)
                self.assertGreaterEqual(adjusted + 1e-15, raw)
            order = list(range(n))
            rng.shuffle(order)
            shuffled_p = [p[i] for i in order]
            self.assertEqual(call_op("core.stats.p_adjust.bonferroni", shuffled_p),
                             [bonferroni[i] for i in order])
            shuffled_bh = call_op("core.stats.p_adjust.bh", shuffled_p)
            for position, index in enumerate(order):
                assert_close(self, shuffled_bh[position], bh[index])
            ranked = sorted(range(n), key=lambda index: p[index])
            for left, right in zip(ranked, ranked[1:]):
                self.assertLessEqual(bh[left], bh[right] + 1e-15)

    def _scan_data(self, rng, n=8, k=3):
        target = [_moderate(rng, -10.0, 10.0) for _ in range(n)]
        cols = [[_moderate(rng, -10.0, 10.0) for _ in range(n)] for _ in range(k)]
        flat = [cols[j][i] for i in range(n) for j in range(k)]
        return target, cols, flat

    def test_pearson_scan_laws(self):
        rng = random.Random(113)
        for _ in range(2):
            target, cols, flat = self._scan_data(rng)
            r = call_op("core.stats.scan.corr.r", target, flat, len(cols))
            self.assertEqual(len(r), len(cols))
            p = call_op("core.stats.scan.corr.p", target, flat, len(cols), 19, 7)
            self.assertEqual(len(p), len(cols))
            for j, col in enumerate(cols):
                self.assertEqual(r[j], call_op("core.f64a.corr.pearson", col, target))
                self.assertEqual(p[j], call_op("core.stats.permutation_test.corr",
                                               col, target, 19, 7 + j))
                self.assertTrue(1.0 / 20.0 <= p[j] <= 1.0)

    def test_spearman_permutation_and_scan_laws(self):
        rng = random.Random(115)
        for _ in range(4):
            n = 8
            x = [rng.uniform(-20.0, 20.0) for _ in range(n)]
            y = [rng.uniform(-20.0, 20.0) for _ in range(n)]
            p = call_op("core.stats.permutation_test.spearman", x, y, 19, 21)
            self.assertTrue(1.0 / 20.0 <= p <= 1.0)
            self.assertEqual(p, call_op("core.stats.permutation_test.spearman", x, y, 19, 21))
            self.assertEqual(p, call_op("core.stats.permutation_test.spearman",
                                        [3.0 * v + 1.0 for v in x],
                                        [5.0 * v - 2.0 for v in y], 19, 21))
        for _ in range(2):
            target, cols, flat = self._scan_data(rng, n=9, k=2)
            r = call_op("core.stats.scan.spearman.r", target, flat, len(cols))
            p = call_op("core.stats.scan.spearman.p", target, flat, len(cols), 19, 5)
            for j, col in enumerate(cols):
                self.assertEqual(r[j], call_op("core.f64a.corr.spearman", col, target))
                self.assertEqual(p[j], call_op("core.stats.permutation_test.spearman",
                                               col, target, 19, 5 + j))

    def test_confirm_bh_laws(self):
        rng = random.Random(116)
        for _ in range(40):
            n = rng.randint(1, 8)
            pd = [rng.uniform(0.0, 1.0) for _ in range(n)]
            ph = [rng.uniform(0.0, 1.0) for _ in range(n)]
            ed = [rng.choice((-1.0, 1.0)) * rng.uniform(0.1, 2.0) for _ in range(n)]
            eh = [rng.choice((-1.0, 1.0)) * rng.uniform(0.1, 2.0) for _ in range(n)]
            alpha = rng.choice((0.01, 0.05, 0.1, 0.2))
            flags = call_op("core.stats.confirm.bh", pd, ed, ph, eh, alpha)
            self.assertEqual(len(flags), n)
            self.assertTrue(all(flag in (0.0, 1.0) for flag in flags))
            for index, flag in enumerate(flags):
                if flag == 1.0:
                    self.assertTrue((ed[index] > 0 and eh[index] > 0)
                                    or (ed[index] < 0 and eh[index] < 0))
                    self.assertLessEqual(ph[index], alpha)
            order = list(range(n))
            rng.shuffle(order)
            permuted = call_op("core.stats.confirm.bh", [pd[i] for i in order],
                               [ed[i] for i in order], [ph[i] for i in order],
                               [eh[i] for i in order], alpha)
            self.assertEqual(permuted, [flags[i] for i in order])
            zero_effect = call_op("core.stats.confirm.bh", pd, [0.0] * n, ph, [0.0] * n, alpha)
            self.assertEqual(zero_effect, [0.0] * n)
        self.assertEqual(call_op("core.stats.confirm.bh", [1.0, 1.0], [1.0, 1.0],
                                 [0.0, 0.0], [1.0, 1.0], 0.05), [0.0, 0.0])

    def test_split_partition_laws(self):
        rng = random.Random(117)
        for _ in range(40):
            n = rng.randint(10, 30)
            percent = rng.randint(10, 90)
            seed = rng.randint(0, 1000)
            x = [rng.uniform(-100.0, 100.0) for _ in range(n)]
            discovery = call_op("core.stats.split.discovery", x, percent, seed)
            holdout = call_op("core.stats.split.holdout", x, percent, seed)
            expected_holdout = n * percent // 100
            self.assertEqual(len(holdout), expected_holdout)
            self.assertEqual(len(discovery), n - expected_holdout)
            self.assertEqual(sorted(discovery + holdout), sorted(x))
            self.assertEqual(discovery, call_op("core.stats.split.discovery", x, percent, seed))
            self.assertEqual(holdout, call_op("core.stats.split.holdout", x, percent, seed))
            mapped = [2.0 * value + 3.0 for value in x]
            mapped_discovery = call_op("core.stats.split.discovery", mapped, percent, seed)
            mapped_holdout = call_op("core.stats.split.holdout", mapped, percent, seed)
            for left, right in zip(mapped_discovery, discovery):
                assert_close(self, left, 2.0 * right + 3.0)
            for left, right in zip(mapped_holdout, holdout):
                assert_close(self, left, 2.0 * right + 3.0)


    def test_fisher_exact_and_bootstrap_median_laws(self):
        rng = random.Random(0xF15E2)
        # Fisher exact 2x2: known symmetric table and probability-sum convention.
        p = call_op("core.stats.fisher_exact", 1, 9, 9, 1)
        self.assertAlmostEqual(p, 0.001093333910671372, places=15)
        self.assertAlmostEqual(call_op("core.stats.fisher_exact", 9, 1, 1, 9), p, places=15)
        self.assertAlmostEqual(call_op("core.stats.fisher_exact", 5, 5, 5, 5), 1.0, places=15)
        for _ in range(80):
            a = rng.randint(0, 20)
            b = rng.randint(0, 20)
            c = rng.randint(0, 20)
            d = rng.randint(0, 20)
            if 0 in (a + b, c + d, a + c, b + d):
                continue
            got = call_op("core.stats.fisher_exact", a, b, c, d)
            self.assertGreaterEqual(got, 0.0)
            self.assertLessEqual(got, 1.0)
            self.assertAlmostEqual(got, call_op("core.stats.fisher_exact", a, c, b, d), places=15)
            self.assertAlmostEqual(got, call_op("core.stats.fisher_exact", d, c, b, a), places=15)

        # Bootstrap median: deterministic, within sample range, scale-location invariant.
        for _ in range(60):
            x = [rng.uniform(-30.0, 30.0) for _ in range(rng.randint(5, 25))]
            bcount = rng.randint(50, 200)
            seed = rng.randrange(0, 2**31)
            alpha = 0.1
            lo, hi = call_op("core.stats.bootstrap_ci.median", x, bcount, seed, alpha)
            self.assertEqual([lo, hi], call_op("core.stats.bootstrap_ci.median", x, bcount, seed, alpha))
            self.assertLessEqual(lo, hi)
            self.assertGreaterEqual(lo, min(x))
            self.assertLessEqual(hi, max(x))
            scale = rng.uniform(0.5, 2.0)
            shift = rng.uniform(-5.0, 5.0)
            mapped = [scale * v + shift for v in x]
            lo2, hi2 = call_op("core.stats.bootstrap_ci.median", mapped, bcount, seed, alpha)
            assert_close(self, lo2, scale * lo + shift)
            assert_close(self, hi2, scale * hi + shift)

    def test_chi_square_laws(self):
        rng = random.Random(0xC0FFEE)
        # Known: perfectly independent table -> statistic 0 -> p = 1.
        self.assertEqual(call_op("core.stats.chi_square", 5, 5, 5, 5), 1.0)
        for _ in range(80):
            a = rng.randint(1, 20)
            b = rng.randint(1, 20)
            c = rng.randint(1, 20)
            d = rng.randint(1, 20)
            p = call_op("core.stats.chi_square", a, b, c, d)
            self.assertGreaterEqual(p, 0.0)
            self.assertLessEqual(p, 1.0)
            # Invariance group of the df=1 statistic: transpose, column swap, 180-degree rotation.
            self.assertAlmostEqual(p, call_op("core.stats.chi_square", b, a, d, c), places=15)
            self.assertAlmostEqual(p, call_op("core.stats.chi_square", a, c, b, d), places=15)
            self.assertAlmostEqual(p, call_op("core.stats.chi_square", d, c, b, a), places=15)
            # Independence (ad == bc) gives statistic 0 -> p = 1.
            if a * d == b * c:
                self.assertEqual(p, 1.0)
            # Determinism: same inputs give the same p.
            self.assertEqual(p, call_op("core.stats.chi_square", a, b, c, d))


    def test_two_proportion_power_and_mde_laws(self):
        power = call_op("core.stats.power.two_proportion", 0.2, 0.5, 12, 120, 17, 0.05)
        self.assertTrue(0.0 <= power <= 1.0)
        self.assertEqual(power, call_op("core.stats.power.two_proportion", 0.2, 0.5, 12, 120, 17, 0.05))
        mde = call_op("core.stats.mde.two_proportion", 0.2, 0.65, 12, 120, 17, 0.05)
        self.assertTrue(0.0 < mde <= 0.8)
        self.assertGreaterEqual(call_op("core.stats.power.two_proportion", 0.2, 0.2 + mde,
                                        12, 120, 17, 0.05), 0.65)


COVERED_BY = {
    "core.stream.f64.window.mean": "test_stream_window_laws",
    "core.stream.f64.window.sum": "test_stream_window_laws",
    "core.tensor.f64.reshape": "test_tensor_round_trip_laws",
    "core.tensor.f64.shape": "test_tensor_round_trip_laws",
    "core.tensor.f64.flatten": "test_tensor_round_trip_laws",
    "core.tensor.f64.index": "test_tensor_round_trip_laws",
    "core.i32.to_f64": "test_i32_to_f64_is_exact_and_monotone",
    "core.f64.add": "test_float_arithmetic_algebraic_laws",
    "core.f64.sub": "test_float_arithmetic_algebraic_laws",
    "core.f64.mul": "test_float_arithmetic_algebraic_laws",
    "core.f64.div": "test_float_arithmetic_algebraic_laws",
    "core.f64.neg": "test_float_neg_abs_sqrt_laws",
    "core.f64.abs": "test_float_neg_abs_sqrt_laws",
    "core.f64.sqrt": "test_float_neg_abs_sqrt_laws",
    "core.f64.eq": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64.ne": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64.lt": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64.le": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64.gt": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64.ge": "test_float_comparisons_are_dual_and_symmetric",
    "core.f64a.len": "test_len_get_and_append",
    "core.f64a.get": "test_len_get_and_append",
    "core.f64a.append": "test_len_get_and_append",
    "core.f64a.sum": "test_summary_statistics_laws",
    "core.f64a.mean": "test_summary_statistics_laws",
    "core.f64a.var.sample": "test_summary_statistics_laws",
    "core.f64a.std.sample": "test_summary_statistics_laws",
    "core.f64a.min": "test_summary_statistics_laws",
    "core.f64a.max": "test_summary_statistics_laws",
    "core.f64a.dot": "test_dot_product_laws",
    "core.f64a.corr.pearson": "test_pearson_correlation_laws",
    "core.bool.assert": "test_bool_assert_laws",
    "core.stats.permutation_test.corr": "test_permutation_tests_laws",
    "core.stats.permutation_test.mean_diff": "test_permutation_tests_laws",
    "core.stats.cohens_d": "test_cohens_d_laws",
    "core.stats.bootstrap_ci.mean": "test_bootstrap_interval_laws",
    "core.stats.bootstrap_ci.corr": "test_bootstrap_interval_laws",
    "core.stats.bootstrap_ci.mean_diff": "test_bootstrap_interval_laws",
    "core.stats.p_adjust.bonferroni": "test_p_adjustment_laws",
    "core.stats.p_adjust.bh": "test_p_adjustment_laws",
    "core.stats.scan.corr.p": "test_pearson_scan_laws",
    "core.stats.scan.corr.r": "test_pearson_scan_laws",
    "core.f64a.rank": "test_rank_and_spearman_laws",
    "core.f64a.corr.spearman": "test_rank_and_spearman_laws",
    "core.stats.permutation_test.spearman": "test_spearman_permutation_and_scan_laws",
    "core.stats.scan.spearman.p": "test_spearman_permutation_and_scan_laws",
    "core.stats.scan.spearman.r": "test_spearman_permutation_and_scan_laws",
    "core.stats.fisher_exact": "test_fisher_exact_and_bootstrap_median_laws",
    "core.stats.bootstrap_ci.median": "test_fisher_exact_and_bootstrap_median_laws",
    "core.stats.chi_square": "test_chi_square_laws",
    "core.f64m.transpose": "test_matrix_transpose_laws",
    "core.f64m.matmul": "test_matrix_matmul_laws",
    "core.stats.power.two_proportion": "test_two_proportion_power_and_mde_laws",
    "core.stats.mde.two_proportion": "test_two_proportion_power_and_mde_laws",
    "core.stats.confirm.bh": "test_confirm_bh_laws",
    "core.stats.split.discovery": "test_split_partition_laws",
    "core.stats.split.holdout": "test_split_partition_laws",
}


class MatrixNumericLaws(unittest.TestCase):
    def test_matrix_transpose_laws(self):
        rng = random.Random(0x4D4154)
        for _ in range(40):
            rows, columns = rng.randint(1, 8), rng.randint(1, 8)
            matrix = [_moderate(rng) for _ in range(rows * columns)]
            transposed = call_op("core.f64m.transpose", matrix, rows, columns)
            self.assertEqual(len(transposed), len(matrix))
            self.assertEqual(call_op("core.f64m.transpose", transposed, columns, rows), matrix)
            self.assertEqual(transposed, call_op("core.f64m.transpose", matrix, rows, columns))

    def test_matrix_matmul_laws(self):
        rng = random.Random(0x4D41554C)
        for _ in range(40):
            rows, inner, columns = (rng.randint(1, 5) for _ in range(3))
            left = [_moderate(rng, -10.0, 10.0) for _ in range(rows * inner)]
            right = [_moderate(rng, -10.0, 10.0) for _ in range(inner * columns)]
            result = call_op("core.f64m.matmul", left, right, rows, inner, columns)
            self.assertEqual(len(result), rows * columns)
            self.assertEqual(result, call_op("core.f64m.matmul", left, right, rows, inner, columns))
            for r in range(rows):
                for col in range(columns):
                    expected = math.fsum(left[r * inner + k] * right[k * columns + col]
                                          for k in range(inner))
                    assert_close(self, result[r * columns + col], expected, rel=1e-13, abs_tol=1e-12)

    def test_stream_window_laws(self):
        rng = random.Random(3101)
        for _ in range(25):
            series = [_moderate(rng) for _ in range(rng.randint(1, 12))]
            window, step = rng.randint(1, len(series)), rng.randint(1, 4)
            total = call_op("core.stream.f64.window.sum", series, window, step)
            mean = call_op("core.stream.f64.window.mean", series, window, step)
            self.assertEqual(len(total), (len(series) - window) // step + 1)
            self.assertEqual(total, [math.fsum(series[i * step:i * step + window]) for i in range(len(total))])
            self.assertEqual(mean, [value / window for value in total])

    def test_tensor_round_trip_laws(self):
        rng = random.Random(3102)
        for _ in range(25):
            rows, columns = rng.randint(1, 4), rng.randint(1, 4)
            data = [_moderate(rng) for _ in range(rows * columns)]
            row, column = rng.randrange(rows), rng.randrange(columns)
            nodes = [{"id": name, "op": "core.input", "version": 1, "inputs": {},
                      "outputs": {"value": "f64[]"}, "attributes": {}} for name in ("x", "d", "i")]
            for node_id, op, inputs, kind in (
                    ("t", "core.tensor.f64.reshape", {"array": "x", "shape": "d"}, "tensor"),
                    ("s", "core.tensor.f64.shape", {"tensor": "t"}, "f64[]"),
                    ("f", "core.tensor.f64.flatten", {"tensor": "t"}, "f64[]"),
                    ("v", "core.tensor.f64.index", {"tensor": "t", "indices": "i"}, "f64")):
                nodes.append({"id": node_id, "op": op, "version": 1, "attributes": {},
                              "inputs": {k: f"{v}.value" for k, v in inputs.items()},
                              "outputs": {"value": kind}})
            module = {"format": "nova.graph/0.1", "module": "tensor-laws", "graphs": [
                {"name": "main", "nodes": nodes,
                 "outputs": {"s": "s.value", "f": "f.value", "v": "v.value"}}]}
            out = execute_module(module, inputs={"x": data, "d": [rows, columns], "i": [row, column]})
            self.assertEqual(out, {"s": [rows, columns], "f": data, "v": data[row * columns + column]})


class NumericPropertyCoverage(unittest.TestCase):
    def test_every_registered_numeric_operation_has_a_property_law(self):
        self.assertEqual(set(COVERED_BY), set(NUM_OPS))
        for op, method_name in COVERED_BY.items():
            with self.subTest(op=op):
                self.assertTrue(callable(getattr(StatisticalOperationLaws, method_name, None)
                                        or getattr(ScalarNumericLaws, method_name, None)
                                        or getattr(ArrayNumericLaws, method_name, None)
                                        or getattr(MatrixNumericLaws, method_name, None)))


if __name__ == "__main__":
    unittest.main()
