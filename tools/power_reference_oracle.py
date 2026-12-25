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


def self_check() -> bool:
    p = power_reference(0.2, 0.5, 12, 120, 17, 0.05)
    return 0.0 <= p <= 1.0 and p == power_reference(0.2, 0.5, 12, 120, 17, 0.05)


if __name__ == "__main__":
    raise SystemExit(0 if self_check() else 1)
