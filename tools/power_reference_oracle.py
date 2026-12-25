#!/usr/bin/env python3
"""Independent reference for NOVA two-proportion power/MDE simulation.

No imports from nova. The algorithm is restated from the ADR contract:
SplitMix64 high 53 bits generate Bernoulli observations; a pooled two-sided
two-proportion z statistic is compared with tabulated normal critical values.
"""
from __future__ import annotations

import math

MASK = (1 << 64) - 1
UNIFORM_SCALE = 1 << 53
CRITICAL = {
    0.10: 1.6448536269514722,
    0.05: 1.959963984540054,
    0.01: 2.5758293035489004,
}


class ReferenceStream:
    def __init__(self, seed: int):
        self.word = seed & MASK

    def uniform53(self) -> int:
        self.word = (self.word + 0x9E3779B97F4A7C15) & MASK
        z = self.word
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return (z ^ (z >> 31)) >> 11


def _rejects(success_a: int, success_b: int, n_a: int, n_b: int, cutoff: float) -> bool:
    pooled_rate = (success_a + success_b) / (n_a + n_b)
    pooled_variance = pooled_rate * (1.0 - pooled_rate) * (1.0 / n_a + 1.0 / n_b)
    if pooled_variance == 0.0:
        return False
    score = (success_a / n_a - success_b / n_b) / math.sqrt(pooled_variance)
    return abs(score) >= cutoff


def power(n1: int, n2: int, p1: float, p2: float, simulations: int, seed: int, alpha: float) -> float:
    stream = ReferenceStream(seed)
    cut1, cut2 = int(p1 * UNIFORM_SCALE), int(p2 * UNIFORM_SCALE)
    critical = CRITICAL[alpha]
    hits = 0
    for _ in range(simulations):
        a = sum(stream.uniform53() < cut1 for _ in range(n1))
        b = sum(stream.uniform53() < cut2 for _ in range(n2))
        hits += _rejects(a, b, n1, n2, critical)
    return hits / simulations


def mde(n1: int, n2: int, p1: float, desired: float, simulations: int, seed: int, alpha: float) -> float:
    low, high = p1, 1.0
    if power(n1, n2, p1, high, simulations, seed, alpha) < desired:
        raise ValueError("target power not reached")
    for _ in range(32):
        midpoint = (low + high) / 2.0
        if power(n1, n2, p1, midpoint, simulations, seed, alpha) >= desired:
            high = midpoint
        else:
            low = midpoint
    return high - p1


if __name__ == "__main__":
    assert power(100, 100, 0.2, 0.2, 2000, 123, 0.05) == power(100, 100, 0.2, 0.2, 2000, 123, 0.05)
    assert 0.0 < mde(80, 80, 0.2, 0.8, 1000, 123, 0.05) < 0.8
