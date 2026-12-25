#!/usr/bin/env python3
"""Independent high-precision reference oracle for PR #134 stats ops.

Stdlib only. No imports from nova.numeric or any implementation under test.

Ops:
- Fisher exact 2x2: two-sided p-value (prob <= observed hypergeometric prob),
  exact arithmetic via Fraction + math.comb.
- Chi-square 2x2 Pearson: statistic as exact Fraction, p-value via a pure-Python
  Decimal regularized gamma Q(0.5, x) reference implementation (df=1).
- Bootstrap median percentile interval: deterministic SplitMix64 (spec contract)
  + percentile interval k=floor(alpha/2*B).

Usage:
  python tools/stats_reference_oracle.py --emit-vectors
  python tools/stats_reference_oracle.py --self-check
"""
from __future__ import annotations

import json
import math
import sys
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction
from typing import Any, Sequence

MASK64 = (1 << 64) - 1


# ---------------------------------------------------------------------------
# SplitMix64 (independent reimplementation from NOVA spec contract)
# ---------------------------------------------------------------------------

class SplitMix64:
    """SplitMix64 (Steele, Lea, Flood 2014). Contract matches NOVA spec."""

    def __init__(self, seed: int) -> None:
        self.state = int(seed) & MASK64

    def next_u64(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        """Uniform integer in [0, n) by rejection sampling (no modulo bias)."""
        n = int(n)
        if n <= 0:
            raise ValueError(f"below() requires n > 0, got {n}")
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            x = self.next_u64()
            if x < limit:
                return x % n


# ---------------------------------------------------------------------------
# Fisher exact 2x2
# ---------------------------------------------------------------------------

def _check_2x2_nonneg_int(a: int, b: int, c: int, d: int) -> tuple[int, int, int, int]:
    vals = (a, b, c, d)
    names = ("a", "b", "c", "d")
    out = []
    for name, v in zip(names, vals):
        if type(v) is not int:
            raise ValueError(f"{name} must be int, got {type(v).__name__}")
        if v < 0:
            raise ValueError(f"{name} must be non-negative, got {v}")
        out.append(v)
    a, b, c, d = out
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    if row1 == 0 or row2 == 0 or col1 == 0 or col2 == 0:
        raise ValueError("every row and column total must be non-zero")
    return a, b, c, d


def fisher_exact_2x2_reference(a: int, b: int, c: int, d: int) -> dict[str, Any]:
    """Two-sided Fisher exact test for 2x2 table [[a,b],[c,d]].

    Convention: p-value is the sum of hypergeometric probabilities of all tables
    with the same margins whose probability is <= the observed table's probability.
    Exact arithmetic via Fraction/math.comb.
    """
    a, b, c, d = _check_2x2_nonneg_int(a, b, c, d)
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    n = row1 + row2
    lo = max(0, col1 - row2)
    hi = min(row1, col1)

    def prob(x: int) -> Fraction:
        return Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), math.comb(n, col1))

    observed = prob(a)
    probs = {x: prob(x) for x in range(lo, hi + 1)}
    p = sum((px for px in probs.values() if px <= observed), Fraction(0, 1))

    # sanity: probabilities sum to 1
    total = sum(probs.values(), Fraction(0, 1))
    if total != 1:
        raise AssertionError(f"hypergeometric probabilities do not sum to 1: {total}")

    return {
        "op": "core.stats.fisher_exact",
        "table": [[a, b], [c, d]],
        "margins": {"row1": row1, "row2": row2, "col1": col1, "col2": col2, "n": n},
        "observed_prob": str(observed),
        "p_fraction": str(p),
        "p_float": float(p),
        "support_size": len(probs),
    }

# ---------------------------------------------------------------------------
# Chi-square 2x2 Pearson (exact statistic + Decimal reference p-value)
# ---------------------------------------------------------------------------

def _decimal_pi(prec: int = 120) -> Decimal:
    """Compute pi to `prec` significant digits using Machin's formula."""
    with localcontext() as ctx:
        ctx.prec = prec + 10
        def atan_inv(m: int) -> Decimal:
            m_dec = Decimal(m)
            m2 = m_dec * m_dec
            term = Decimal(1) / m_dec
            total = term
            k = 1
            while True:
                term = -term / m2
                contrib = term / (2 * k + 1)
                total += contrib
                if abs(contrib) < Decimal(10) ** (-(prec + 10)):
                    break
                k += 1
            return total
        pi = 4 * (4 * atan_inv(5) - atan_inv(239))
    return +pi  # round to current context


def _gamma_q_series(a: Decimal, x: Decimal, prec: int) -> Decimal:
    """Regularized lower gamma P(a,x) via series, returns Q(a,x)=1-P(a,x).

    Used when x < a+1. Series:
      P(a,x) = e^(-x) * x^a / Gamma(a) * sum_{n=0}^{inf} x^n / (a*(a+1)*...*(a+n))
    """
    with localcontext() as ctx:
        ctx.prec = prec + 20
        # compute ln prefix: a*ln(x) - x - ln_gamma(a)
        if a != Decimal('0.5'):
            raise ValueError('reference implementation currently supports a=0.5 (chi-square df=1)')
        ln_gamma_a = (_decimal_pi(prec + 20).ln() / Decimal(2))  # ln(gamma(0.5))
        prefix = (a * x.ln() - x - ln_gamma_a).exp()
        # series sum
        ap = a
        term = Decimal(1) / ap
        total = term
        n = 1
        while True:
            ap = ap + 1
            term = term * x / ap
            total += term
            if abs(term) < abs(total) * Decimal(10) ** (-(prec + 10)):
                break
            n += 1
            if n > 200000:
                raise RuntimeError("gamma_q_series did not converge")
        p = prefix * total
        # clamp numerical noise
        if p < 0:
            p = Decimal(0)
        if p > 1:
            p = Decimal(1)
        return Decimal(1) - p


def _gamma_q_cf(a: Decimal, x: Decimal, prec: int) -> Decimal:
    """Regularized upper gamma Q(a,x) via continued fraction (Lentz).

    Used when x >= a+1.
    CF: Q(a,x) = e^(-x)*x^a/Gamma(a) * 1/(x+1-a - 1*(1-a)/(x+3-a - ...))
    Standard NR Lentz form with b_0=x+1-a, a_n=-n*(n-a), b_n=x+2n+1-a.
    """
    with localcontext() as ctx:
        ctx.prec = prec + 20
        if a != Decimal('0.5'):
            raise ValueError('reference implementation currently supports a=0.5 (chi-square df=1)')
        ln_gamma_a = (_decimal_pi(prec + 20).ln() / Decimal(2))  # ln(gamma(0.5))
        prefix = (a * x.ln() - x - ln_gamma_a).exp()
        tiny = Decimal(10) ** (-(prec + 30))
        b0 = x + Decimal(1) - a
        f = b0 if b0 != 0 else tiny
        c = f
        d = Decimal(0)
        for i in range(1, 500000):
            an = -Decimal(i) * (Decimal(i) - a)
            bn = x + Decimal(2 * i) + Decimal(1) - a
            d = bn + an * d
            if abs(d) < tiny:
                d = tiny
            c = bn + an / c
            if abs(c) < tiny:
                c = tiny
            d = Decimal(1) / d
            delta = c * d
            f = f * delta
            if abs(delta - Decimal(1)) < Decimal(10) ** (-(prec + 5)):
                break
        else:
            raise RuntimeError("gamma_q_cf did not converge")
        q = prefix / f
        if q < 0:
            q = Decimal(0)
        if q > 1:
            q = Decimal(1)
        return q


def regularized_gamma_q(a: Decimal | float | int, x: Decimal | float | int, prec: int = 80) -> Decimal:
    """Regularized upper incomplete gamma Q(a,x) = 1 - P(a,x).

    Pure-Python Decimal reference. Supports a=0.5 (chi-square df=1 case).
    """
    with localcontext() as ctx:
        ctx.prec = prec + 20
        a = Decimal(str(a)) if not isinstance(a, Decimal) else a
        x = Decimal(str(x)) if not isinstance(x, Decimal) else x
        if a <= 0:
            raise ValueError(f"a must be > 0, got {a}")
        if x < 0:
            raise ValueError(f"x must be >= 0, got {x}")
        if x == 0:
            return Decimal(1)
        # For very large x, Q underflows to 0 (beyond any float/decimal practical range).
        if x > Decimal('1e9'):
            return Decimal(0)
        try:
            if x < a + 1:
                return _gamma_q_series(a, x, prec)
            return _gamma_q_cf(a, x, prec)
        except (OverflowError, Exception) as e:
            # Underflow in exp(-x) for extreme x => Q is effectively 0.
            if 'underflow' in str(e).lower() or 'overflow' in str(e).lower():
                return Decimal(0)
            raise


def erfc_decimal(x: Decimal | float | int, prec: int = 80) -> Decimal:
    """Complementary error function erfc(x) via regularized gamma Q relation.

    For x >= 0: erfc(x) = Q(0.5, x^2).
    For x < 0:  erfc(x) = 2 - erfc(-x).
    """
    with localcontext() as ctx:
        ctx.prec = prec + 20
        x = Decimal(str(x)) if not isinstance(x, Decimal) else x
        if x == 0:
            return Decimal(1)
        if x < 0:
            return Decimal(2) - erfc_decimal(-x, prec)
        # erfc(x) = Q(0.5, x^2)
        return regularized_gamma_q(Decimal('0.5'), x * x, prec)

def chi2_pearson_2x2_reference(a: int, b: int, c: int, d: int, *, prec: int = 80) -> dict[str, Any]:
    """Pearson chi-square statistic and df=1 p-value for 2x2 table [[a,b],[c,d]].

    Statistic: exact Fraction chi2 = n*(a*d - b*c)^2 / (row1*row2*col1*col2)
    P-value: Q(0.5, chi2/2) = erfc(sqrt(chi2/2)), computed via pure-Python Decimal.
    """
    a, b, c, d = _check_2x2_nonneg_int(a, b, c, d)
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    n = row1 + row2
    # Exact Fraction statistic
    denom = Fraction(row1 * row2 * col1 * col2, 1)
    numer = Fraction(n * (a * d - b * c) * (a * d - b * c), 1)
    chi2_frac = Fraction(numer, denom)
    chi2_float = float(chi2_frac)

    # p-value for df=1: Q(0.5, chi2/2) = erfc(sqrt(chi2/2))
    # Use Decimal from the exact fraction for the p-value input.
    with localcontext() as ctx:
        ctx.prec = prec + 20
        chi2_dec = Decimal(chi2_frac.numerator) / Decimal(chi2_frac.denominator)
        x = chi2_dec / Decimal(2)  # argument to Q(0.5, x)
        p_dec = regularized_gamma_q(Decimal('0.5'), x, prec)

    # also provide erfc form for cross-check
    with localcontext() as ctx:
        ctx.prec = prec + 20
        chi2_dec = Decimal(chi2_frac.numerator) / Decimal(chi2_frac.denominator)
        p_erfc = erfc_decimal((chi2_dec / Decimal(2)).sqrt(), prec)

    # round to a stable string
    p_str = format(p_dec, f'.{min(prec, 60)}f').rstrip('0').rstrip('.')
    p_erfc_str = format(p_erfc, f'.{min(prec, 60)}f').rstrip('0').rstrip('.')
    return {
        "op": "core.stats.chi2_2x2",
        "table": [[a, b], [c, d]],
        "margins": {"row1": row1, "row2": row2, "col1": col1, "col2": col2, "n": n},
        "chi2_fraction": str(chi2_frac),
        "chi2_float": chi2_float,
        "df": 1,
        "p_value_decimal": p_str,
        "p_value_erfc_decimal": p_erfc_str,
        "p_value_float": float(p_dec),
        "prec": prec,
    }


# ---------------------------------------------------------------------------
# Bootstrap median percentile interval (SplitMix64 contract)
# ---------------------------------------------------------------------------

def _check_resampling(b: int, n: int, max_permutations: int = 10000, max_permutation_work: int = 1_000_000) -> None:
    if type(b) is not int or b < 1 or b > max_permutations:
        raise ValueError(f"resamples must be between 1 and {max_permutations}, got {b}")
    if b * n > max_permutation_work:
        raise ValueError(
            f"resamples x length = {b * n} exceeds the work limit of {max_permutation_work}"
        )


def _percentile_interval(sorted_values: list[float], b: int, alpha: float) -> tuple[float, float]:
    k = int(alpha / 2 * b)
    return (sorted_values[k], sorted_values[b - 1 - k])


def _median_midpoint_safe(a: float, b: float) -> float:
    """Overflow-safe midpoint of two finite floats, preserving signed zero."""
    if a == 0.0 and b == 0.0:
        if math.copysign(1.0, a) < 0.0 and math.copysign(1.0, b) < 0.0:
            return -0.0
        return 0.0
    if a == b:
        return a
    if (a < 0.0) != (b < 0.0):
        return (a + b) / 2.0
    return a + (b - a) / 2.0


def _median_of_sorted(sample: list[float]) -> float:
    n = len(sample)
    mid = n // 2
    if n % 2 == 1:
        return sample[mid]
    m = _median_midpoint_safe(sample[mid - 1], sample[mid])
    if not math.isfinite(m):
        raise OverflowError('median overflow: result is not finite')
    return m


def bootstrap_ci_median_reference(
    x: Sequence[float],
    b: int,
    seed: int,
    alpha: float,
    *,
    max_permutations: int = 10000,
    max_permutation_work: int = 1_000_000,
) -> dict[str, Any]:
    """Percentile bootstrap CI for the median.

    Contract (matches NOVA spec/numeric.py):
    - RNG: SplitMix64(seed) where seed is reduced mod 2^64 for state init.
    - Each of B resamples draws n indices via below(n) (one continuing stream).
    - Median of each resample: sort sample, middle or average of two middles.
    - Percentile interval: sort B medians, k=floor(alpha/2*B), (sorted[k], sorted[B-1-k]).
    """
    if len(x) < 1:
        raise ValueError("bootstrap median requires at least 1 value")
    if not (isinstance(alpha, (int, float)) and math.isfinite(float(alpha)) and 0.0 < float(alpha) < 1.0):
        raise ValueError(f"alpha must be strictly between 0 and 1, got {alpha!r}")
    if type(seed) is not int:
        raise ValueError(f"seed must be int, got {type(seed).__name__}")
    alpha = float(alpha)
    x = [float(v) for v in x]
    for i, v in enumerate(x):
        if not math.isfinite(v):
            raise ValueError(f"x[{i}] must be finite, got {v!r}")
    _check_resampling(b, len(x), max_permutations, max_permutation_work)
    n = len(x)
    rng = SplitMix64(seed)
    values: list[float] = []
    for _ in range(b):
        sample = sorted(x[rng.below(n)] for _ in range(n))
        values.append(_median_of_sorted(sample))
    sorted_vals = sorted(values)
    k = int(alpha / 2 * b)
    lo, hi = sorted_vals[k], sorted_vals[b - 1 - k]
    return {
        "op": "core.stats.bootstrap_ci.median",
        "x": x,
        "n": n,
        "b": b,
        "seed": seed,
        "alpha": alpha,
        "k": k,
        "lo": lo,
        "hi": hi,
        "median_values_first5": sorted_vals[:5],
        "median_values_last5": sorted_vals[-5:],
    }

# ---------------------------------------------------------------------------
# Golden vectors / CLI
# ---------------------------------------------------------------------------

def _frac(v: Fraction) -> str:
    return str(v)


def generate_golden_vectors() -> dict[str, Any]:
    """Deterministic reference vectors for oracle/regression use."""
    vectors: dict[str, Any] = {
        "schema": "nova.stats_reference_oracle.v1",
        "note": "Independent reference values (stdlib Fraction/Decimal/SplitMix64).",
        "fisher_exact_2x2": [],
        "chi2_pearson_2x2": [],
        "bootstrap_ci_median": [],
    }

    fisher_cases = [
        # (a,b,c,d, label)
        (1, 9, 9, 1, "small_asymmetric"),
        (2, 7, 8, 3, "moderate"),
        (0, 5, 5, 0, "zero_diagonal"),
        (5, 0, 0, 5, "zero_off_diagonal"),
        (10, 10, 10, 10, "balanced_10"),
        (1, 1, 1, 1, "tiny_balanced"),
        (3, 0, 0, 3, "2x2_all_one_side"),
        (20, 15, 10, 25, "larger_counts"),
        (0, 1, 1, 0, "minimal_2_nz_margins"),
        (100, 0, 0, 100, "large_zero_off"),
    ]
    for a, b, c, d, label in fisher_cases:
        r = fisher_exact_2x2_reference(a, b, c, d)
        r["label"] = label
        vectors["fisher_exact_2x2"].append(r)

    chi2_cases = [
        (10, 10, 10, 10, "balanced_equal"),
        (1, 9, 9, 1, "small_asymmetric"),
        (2, 7, 8, 3, "moderate"),
        (20, 15, 10, 25, "larger_counts"),
        (5, 0, 0, 5, "extreme_separation"),
        (0, 5, 5, 0, "extreme_separation_alt"),
        (50, 50, 50, 50, "balanced_50"),
        (1, 99, 99, 1, "strong_assoc_large"),
        (30, 70, 70, 30, "moderate_large"),
        (1, 0, 0, 1, "minimal_extreme"),
    ]
    for a, b, c, d, label in chi2_cases:
        r = chi2_pearson_2x2_reference(a, b, c, d, prec=80)
        r["label"] = label
        vectors["chi2_pearson_2x2"].append(r)

    bootstrap_cases = [
        ([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05, "odd_n_basic"),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 200, 42, 0.05, "even_n_basic"),
        ([9.0, 1.0, 5.0, 3.0, 7.0], 500, 12345, 0.10, "unsorted_input"),
        ([0.0, 0.0, 0.0, 0.0, 1.0], 200, 7, 0.05, "skewed_zeros"),
        ([-5.0, -1.0, 0.0, 1.0, 5.0], 300, 99, 0.05, "signed_values"),
        ([3.14], 100, 1, 0.10, "n1_singleton"),
        ([1.0, 100.0], 200, 2024, 0.05, "n2_extreme_spread"),
        ([10.0, 20.0, 20.0, 20.0, 30.0], 400, 314159, 0.05, "ties"),
        ([1e6, 2e6, 3e6, 4e6, 5e6], 200, 77, 0.05, "large_magnitude"),
        ([1e-9, 2e-9, 3e-9, 4e-9, 5e-9], 200, 77, 0.05, "tiny_magnitude"),
    ]
    for x, b, seed, alpha, label in bootstrap_cases:
        r = bootstrap_ci_median_reference(x, b, seed, alpha)
        r["label"] = label
        vectors["bootstrap_ci_median"].append(r)

    # Reproducibility probe: same input twice
    a = bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
    b2 = bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
    vectors["reproducibility_probe"] = {
        "same": a["lo"] == b2["lo"] and a["hi"] == b2["hi"],
        "lo": a["lo"],
        "hi": a["hi"],
    }

    # SplitMix64 stream probe (first 5 below(10) from seed 42)
    rng = SplitMix64(42)
    vectors["splitmix64_probe"] = {
        "seed": 42,
        "below_10_first5": [rng.below(10) for _ in range(5)],
        "note": "Deterministic contract probe for SplitMix64 below(n).",
    }

    return vectors


def self_check() -> dict[str, Any]:
    """Quick internal sanity checks (no external deps)."""
    results = []

    # Fisher: symmetric table should give p=1
    r = fisher_exact_2x2_reference(10, 10, 10, 10)
    results.append({"name": "fisher_symmetric_p1", "ok": r["p_float"] == 1.0, "p": r["p_float"]})

    # Fisher: Lady tasting tea-like  (small) known p
    # [[4,0],[0,4]] -> p = 2 * (C(4,4)*C(4,0)/C(8,4)) = 2 * (1/70) = 1/35
    r = fisher_exact_2x2_reference(4, 0, 0, 4)
    results.append({"name": "fisher_4_0_0_4", "ok": r["p_fraction"] == "1/35", "p_fraction": r["p_fraction"]})

    # Chi2: balanced table -> chi2=0, p=1
    r = chi2_pearson_2x2_reference(10, 10, 10, 10)
    results.append({"name": "chi2_balanced_zero", "ok": r["chi2_fraction"] == "0" and abs(r["p_value_float"] - 1.0) < 1e-15, "chi2": r["chi2_fraction"], "p": r["p_value_float"]})

    # Chi2: known value for [[1,9],[9,1]] n=20
    # chi2 = 20*(1*1 - 9*9)^2 / (10*10*10*10) = 20*(-80)^2 / 10000 = 20*6400/10000 = 128000/10000 = 64/5 = 12.8
    r = chi2_pearson_2x2_reference(1, 9, 9, 1)
    results.append({"name": "chi2_1_9_9_1", "ok": r["chi2_fraction"] == "64/5", "chi2": r["chi2_fraction"], "p": r["p_value_float"]})

    # Bootstrap median reproducibility
    a = bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
    b = bootstrap_ci_median_reference([1.0, 2.0, 3.0, 4.0, 5.0], 200, 42, 0.05)
    results.append({"name": "bootstrap_reproducible", "ok": a["lo"] == b["lo"] and a["hi"] == b["hi"], "lo": a["lo"], "hi": a["hi"]})

    # erfc(0) == 1
    e0 = erfc_decimal(0, 60)
    results.append({"name": "erfc_0", "ok": e0 == Decimal(1), "value": str(e0)})

    # Q(0.5, 0.5) = erfc(sqrt(0.5))
    q = regularized_gamma_q(Decimal('0.5'), Decimal('0.5'), 60)
    # reference ~ 0.3173105078629141
    results.append({"name": "gamma_q_known", "ok": abs(float(q) - 0.3173105078629141) < 1e-12, "value": str(q)[:30]})

    ok = all(r["ok"] for r in results)
    return {"ok": ok, "checks": results}


def main(argv: list[str]) -> int:
    if "--emit-vectors" in argv:
        vectors = generate_golden_vectors()
        json.dump(vectors, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0
    if "--self-check" in argv:
        res = self_check()
        json.dump(res, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0 if res["ok"] else 1

    # default: emit vectors
    vectors = generate_golden_vectors()
    json.dump(vectors, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
