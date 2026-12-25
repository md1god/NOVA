from __future__ import annotations

import math
import unittest
from fractions import Fraction

from nova import NovaError
from nova.core import execute_module
from nova.numeric import chi_square_2x2
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


def run_both(src: str, inputs: dict | None = None) -> dict:
    module = parse_text(src)
    ref = execute_module(module, inputs=inputs)
    py = execute_module_compiled(module, inputs=inputs)
    assert ref == py
    return ref


class ChiSquare2x2Tests(unittest.TestCase):
    def test_golden_vectors(self):
        # Pearson chi-square (no continuity correction), df=1.
        # Expected p-values are the deterministic Decimal reference (portable).
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        cases = [
            ((1, 9, 9, 1), 0.00034661935113466697),
            ((5, 5, 5, 5), 1.0),
            ((0, 10, 10, 0), 7.744216431044084e-06),
            ((10, 0, 0, 10), 7.744216431044084e-06),
            ((5, 0, 0, 5), 0.0015654022580025497),
            ((2, 8, 7, 3), 0.024618761380815177),
            ((12, 5, 6, 11), 0.039250330467692836),
            ((3, 1, 1, 3), 0.15729920705028513),
            ((20, 0, 0, 20), 2.539628589470865e-10),
            ((7, 3, 4, 6), 0.17752985241215347),
            ((1, 2, 3, 4), 0.7781596861761658),
            ((0, 5, 5, 0), 0.0015654022580025497),
        ]
        for (a, b, c, d), expected in cases:
            with self.subTest(table=(a, b, c, d)):
                out = run_both(src, {"a": a, "b": b, "c": c, "d": d})
                self.assertEqual(out["p"], expected)
                self.assertGreaterEqual(out["p"], 0.0)
                self.assertLessEqual(out["p"], 1.0)

    def test_symmetry(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        tables = [(1, 9, 9, 1), (2, 8, 7, 3), (5, 0, 0, 5), (12, 5, 6, 11), (0, 10, 10, 0)]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d)):
                base = run_both(src, {"a": a, "b": b, "c": c, "d": d})["p"]
                # row swap, column swap, transpose-like symmetries
                self.assertEqual(base, run_both(src, {"a": c, "b": d, "c": a, "d": b})["p"])
                self.assertEqual(base, run_both(src, {"a": b, "b": a, "c": d, "d": c})["p"])
                self.assertEqual(base, run_both(src, {"a": d, "b": c, "c": b, "d": a})["p"])

    def test_zero_cells_allowed_when_margins_nonzero(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        # zero cells are fine as long as every row/column total is non-zero
        out = run_both(src, {"a": 0, "b": 5, "c": 5, "d": 1})
        self.assertTrue(0.0 <= out["p"] <= 1.0)
        # one zero corner with all margins positive
        out2 = run_both(src, {"a": 0, "b": 1, "c": 1, "d": 1})
        self.assertTrue(0.0 <= out2["p"] <= 1.0)

    def test_rejects_bad_tables(self):
        src = """
module m
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
"""
        bad = [
            {"a": -1, "b": 1, "c": 1, "d": 1},   # negative
            {"a": 0, "b": 0, "c": 1, "d": 1},     # zero row total
            {"a": 1, "b": 1, "c": 0, "d": 0},     # zero row total
            {"a": 0, "b": 1, "c": 0, "d": 1},     # zero column total
            {"a": 1, "b": 0, "c": 1, "d": 0},     # zero column total
        ]
        for inputs in bad:
            with self.subTest(inputs=inputs):
                with self.assertRaises(NovaError):
                    run_both(src, inputs)

    def test_deterministic_portability_repeated(self):
        # Pure-Python Decimal algorithm: identical result across repeated calls/platforms.
        cases = [(1, 9, 9, 1), (2, 8, 7, 3), (20, 0, 0, 20), (7, 3, 4, 6)]
        for a, b, c, d in cases:
            with self.subTest(table=(a, b, c, d)):
                results = [chi_square_2x2(a, b, c, d, "test") for _ in range(5)]
                self.assertEqual(len(set(map(repr, results))), 1)
                # also deterministic across row/col permutation equivalence already checked,
                # but confirm the exact repr is stable
                self.assertEqual(results[0], chi_square_2x2(a, b, c, d, "test"))

    def test_no_libm_erf_erfc_in_implementation(self):
        # Portability contract: must not call math.erf/erfc or other libm transcendentals.
        import inspect
        import nova.numeric as numeric

        source = inspect.getsource(numeric)
        # Check for actual calls (not mentions in comments/docstrings).
        forbidden_calls = ["math.erf(", "math.erfc(", "math.exp(", "math.log(", "math.gamma(", "math.lgamma("]
        for name in forbidden_calls:
            self.assertNotIn(name, source, f"forbidden transcendental call used: {name}")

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
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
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
            (1, 2, 3, 4),
            (0, 5, 5, 0),
        ]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d)):
                got = run_both(src, {"a": a, "b": b, "c": c, "d": d})["p"]
                _, expected, _, _ = scipy_stats.chi2_contingency([[a, b], [c, d]], correction=False)
                self.assertTrue(math.isclose(got, float(expected), rel_tol=0, abs_tol=1e-12),
                                msg=f"scipy={expected} nova={got}")

    def test_underflow_fail_closed_and_normal_not_affected(self):
        # For finite chi2 > 0 the true p-value is mathematically > 0. If Decimal
        # reference is > 0 but float conversion underflows to 0.0, fail closed.
        from decimal import Decimal, localcontext

        # This table gives chi2=1600, x=800, p ~ 7.3e-350 (positive but below binary64).
        with self.assertRaises(NovaError) as ctx:
            chi_square_2x2(800, 0, 0, 800, "test")
        msg = str(ctx.exception)
        self.assertIn("underflows to 0.0 in binary64", msg)
        self.assertIn("Decimal reference=", msg)

        # Sanity: Decimal reference is indeed positive for that case.
        with localcontext() as dctx:
            dctx.prec = 120
            # x = chi2/2 = 800
            # Q(1/2, 800) is tiny but > 0
            from nova.numeric import _regularized_gamma_q_half
            q = _regularized_gamma_q_half(Decimal(800))
        self.assertGreater(q, Decimal(0))
        self.assertEqual(float(q), 0.0)  # confirms the underflow condition

        # Normal non-underflow cases are unaffected (return finite non-zero/valid p).
        normal = chi_square_2x2(400, 0, 0, 400, "test")  # p ~ 5.4e-176, representable
        self.assertGreater(normal, 0.0)
        self.assertTrue(math.isfinite(normal))
        self.assertEqual(chi_square_2x2(5, 5, 5, 5, "test"), 1.0)
        self.assertEqual(chi_square_2x2(1, 9, 9, 1, "test"), 0.00034661935113466697)

    def test_fisher_exact_underflow_fail_closed(self):
        # Similar false-zero risk: exact rational Fisher p-value can be > 0 but
        # underflow to 0.0 in binary64 for extreme valid tables.
        from nova.numeric import fisher_exact_2x2

        with self.assertRaises(NovaError) as ctx:
            fisher_exact_2x2(0, 600, 600, 0, "test")
        msg = str(ctx.exception)
        self.assertIn("underflow", msg.lower())
        self.assertIn("0.0", msg)

        # Normal case unaffected.
        self.assertAlmostEqual(fisher_exact_2x2(1, 9, 9, 1, "test"), 0.001093333910671372, places=15)

    def test_matches_high_precision_decimal_reference(self):
        # Independent high-precision reference using Decimal + mpmath-free formula.
        # Computes Q(1/2, chi2/2) via a separate Decimal implementation (same math,
        # independent code path in test) as a cross-check on the algorithm.
        from decimal import Decimal, localcontext

        def ref_q_half(x_dec: Decimal, prec: int = 100) -> Decimal:
            # Independent reference: series/Lentz with different structure.
            with localcontext() as ctx:
                ctx.prec = prec
                if x_dec == 0:
                    return Decimal(1)
                a = Decimal("0.5")
                # pi via Machin-like not needed; use Decimal sqrt of known pi constant
                pi = Decimal("3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117067982148086513282306647")
                sqrt_pi = pi.sqrt()
                # exp(-x) via series with range reduction
                def exp_neg(x):
                    if x == 0:
                        return Decimal(1)
                    k = 0
                    y = x
                    while y > 1:
                        y = y / 2
                        k += 1
                    t = -x / (Decimal(2) ** k)
                    term = Decimal(1)
                    total = Decimal(1)
                    n = 1
                    while True:
                        term = term * t / Decimal(n)
                        nt = total + term
                        if nt == total:
                            break
                        total = nt
                        n += 1
                    for _ in range(k):
                        total = total * total
                    return total

                factor = exp_neg(x_dec) * x_dec.sqrt() / sqrt_pi
                if x_dec < a + 1:
                    ap = a
                    term = Decimal(1) / ap
                    s = term
                    n = 1
                    while True:
                        ap += 1
                        term *= x_dec / ap
                        ns = s + term
                        if ns == s:
                            break
                        s = ns
                        n += 1
                    return Decimal(1) - factor * s
                # Lentz CF
                b0 = x_dec + 1 - a
                tiny = Decimal("1e-80")
                c = Decimal("1e80")
                d = Decimal(1) / b0
                h = d
                i = 1
                while True:
                    an = -Decimal(i) * (Decimal(i) - a)
                    b0 = b0 + 2
                    d = an * d + b0
                    if abs(d) < tiny:
                        d = tiny
                    c = b0 + an / c
                    if abs(c) < tiny:
                        c = tiny
                    d = Decimal(1) / d
                    delta = d * c
                    h *= delta
                    if abs(delta - 1) <= Decimal("1e-90"):
                        break
                    i += 1
                return factor * h

        tables = [(1, 9, 9, 1), (2, 8, 7, 3), (5, 0, 0, 5), (12, 5, 6, 11), (20, 0, 0, 20)]
        for a, b, c, d in tables:
            with self.subTest(table=(a, b, c, d)):
                row1, row2, col1, col2 = a + b, c + d, a + c, b + d
                n = row1 + row2
                numer = n * (a * d - b * c) * (a * d - b * c)
                denom = row1 * row2 * col1 * col2
                x = Decimal(numer) / (Decimal(2) * Decimal(denom))
                expected = float(ref_q_half(x, prec=100))
                got = chi_square_2x2(a, b, c, d, "test")
                self.assertTrue(math.isclose(got, expected, rel_tol=0, abs_tol=1e-15),
                                msg=f"ref={expected!r} got={got!r}")


if __name__ == "__main__":
    unittest.main()
