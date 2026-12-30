#!/usr/bin/env python3
"""Independent exact-Fisher calibration oracle for NOVA S2-5.

Stdlib only; no imports from nova. SplitMix64, Bernoulli sampling, and the
probability-ordering two-sided Fisher test are independently implemented.
"""
from __future__ import annotations

import math
from fractions import Fraction


MASK64 = (1 << 64) - 1


class ReferenceSplitMix64:
    def __init__(self, seed: int):
        self.state = seed & MASK64

    def next(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)


def fisher_probability_ordered(a: int, b: int, c: int, d: int) -> Fraction:
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    if min(row1, row2, col1, col2) == 0:
        return Fraction(1)
    total = row1 + row2
    lo, hi = max(0, col1 - row2), min(row1, col1)
    denom = math.comb(total, col1)

    def mass(x: int) -> Fraction:
        return Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), denom)

    observed = mass(a)
    return sum((mass(x) for x in range(lo, hi + 1) if mass(x) <= observed), Fraction(0))


def power_reference(p0: float, p1: float, n: int, simulations: int,
                    seed: int, alpha: float) -> float:
    cut0, cut1 = int(p0 * (1 << 53)), int(p1 * (1 << 53))
    rng = ReferenceSplitMix64(seed)
    rejected = 0
    for _ in range(simulations):
        c0 = sum((rng.next() >> 11) < cut0 for _ in range(n))
        c1 = sum((rng.next() >> 11) < cut1 for _ in range(n))
        p = fisher_probability_ordered(c1, n - c1, c0, n - c0)
        rejected += p <= Fraction.from_float(alpha)
    return rejected / simulations


def mde_reference(p0: float, target: float, n: int, simulations: int,
                  seed: int, alpha: float) -> float:
    low, high = 0.0, 1.0 - p0
    if power_reference(p0, 1.0, n, simulations, seed, alpha) < target:
        raise ValueError("unattainable")
    for _ in range(24):
        mid = (low + high) / 2.0
        if power_reference(p0, p0 + mid, n, simulations, seed, alpha) >= target:
            high = mid
        else:
            low = mid
    return high


def effective_probability(p: float) -> Fraction:
    return Fraction(int(p * (1 << 53)), 1 << 53)


def exact_fisher_power(p0: float, p1: float, sample_size: int, alpha: float) -> Fraction:
    control_probability = effective_probability(p0)
    treatment_probability = effective_probability(p1)
    threshold = Fraction.from_float(float(alpha))
    n = sample_size
    control_pmf = [
        math.comb(n, c) * control_probability ** c * (1 - control_probability) ** (n - c)
        for c in range(n + 1)
    ]
    treatment_pmf = [
        math.comb(n, t) * treatment_probability ** t * (1 - treatment_probability) ** (n - t)
        for t in range(n + 1)
    ]
    return sum(
        (treatment_pmf[t] * control_pmf[c]
         for t in range(n + 1)
         for c in range(n + 1)
         if fisher_probability_ordered(t, n - t, c, n - c) <= threshold),
        Fraction(0),
    )


POWER_CALIBRATION_CASES = (
    (0.0, 0.0, 2, 17, -(2**31), 0.05),
    (1.0, 1.0, 3, 19, 2**31 - 1, 0.1),
    (0.0, 1.0, 10, 41, -1, 0.01),
    (0.1, 0.1, 8, 64, 0, 0.05),
    (0.1, 0.3, 10, 80, 1, 0.05),
    (0.2, 0.5, 12, 120, 17, 0.05),
    (0.3, 0.7, 10, 64, -7, 0.05),
    (0.8, 0.2, 9, 50, 99, 0.1),
    (0.01, 0.99, 6, 40, 42, 0.05),
    (0.5, 0.6, 20, 60, 2**31 - 1, 0.05),
    (0.25, 0.25, 12, 75, -(2**31), 0.1),
    (0.9, 0.95, 15, 55, -12345, 0.01),
    (0.05, 0.05, 6, 33, 5, 0.5),
    (0.4, 0.8, 14, 90, 31, 0.05),
    (0.6, 0.6, 7, 45, -99, 0.1),
    (0.0, 0.25, 5, 29, 2026, 0.05),
    (0.75, 1.0, 8, 37, -2026, 0.01),
    (0.3, 0.3, 4, 23, 7, 0.2),
    (0.2, 0.9, 18, 100, -17, 0.05),
    (0.95, 0.95, 11, 47, 123456789, 0.05),
    (0.15, 0.45, 12, 65, -123456789, 0.05),
    (0.5, 0.9, 16, 70, 61, 0.01),
    (0.0, 0.5, 3, 31, 2**31 - 1, 0.1),
    (0.25, 0.75, 4, 29, -1, 0.01),
)

MDE_CALIBRATION_CASES = (
    (0.2, 0.8, 12, 120, 17, 0.05),
    (0.1, 0.7, 10, 80, 5, 0.1),
    (0.5, 0.9, 15, 60, -3, 0.05),
    (0.0, 0.8, 8, 50, 123, 0.05),
    (0.2, 0.65, 12, 120, 17, 0.05),
    (0.0, 0.7, 6, 41, -(2**31), 0.05),
    (0.1, 0.6, 12, 60, -7, 0.05),
    (0.2, 0.9, 20, 100, 31, 0.01),
    (0.3, 0.95, 20, 80, 11, 0.05),
)


def calibration_cases():
    return POWER_CALIBRATION_CASES, MDE_CALIBRATION_CASES


def self_check() -> bool:
    p = power_reference(0.2, 0.5, 12, 120, 17, 0.05)
    alpha = Fraction.from_float(0.05)
    return (
        0.0 <= p <= 1.0
        and p == power_reference(0.2, 0.5, 12, 120, 17, 0.05)
        and exact_fisher_power(0.0, 1.0, 10, 0.01) == 1
        and exact_fisher_power(0.0, 0.0, 5, 0.05) == 0
        and exact_fisher_power(0.2, 0.2, 8, 0.05) <= alpha
    )


if __name__ == "__main__":
    raise SystemExit(0 if self_check() else 1)
