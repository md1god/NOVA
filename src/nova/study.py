"""Power/leakage/replication/negative-result workflow helpers (U11-3).

Deterministic, pure-Python calculations (no sampling, no network).
"""
from __future__ import annotations

from dataclasses import dataclass
import math


def power_two_proportion(p1: float, p2: float, n: int, alpha: float = 0.05) -> float:
    """Approximate normal-approximation power for two-proportion z test (two-sided).

    Independent reference formula (no NOVA stats code used).
    """
    if not (0 < p1 < 1 and 0 < p2 < 1):
        raise ValueError("p1/p2 must be in (0,1)")
    if n <= 0 or not (0 < alpha < 1):
        raise ValueError("invalid n/alpha")
    effect = abs(p1 - p2)
    se = math.sqrt(p1 * (1 - p1) / n + p2 * (1 - p2) / n)
    if se == 0:
        return 1.0
    z_alpha = 1.959963984540054  # two-sided alpha=0.05
    if alpha != 0.05:
        # minimal inverse-normal approximation via Acklam-less rational fallback for common cases
        # support common alpha values deterministically
        common = {0.10: 1.6448536269514722, 0.01: 2.5758293035489004}
        if alpha not in common:
            raise ValueError("alpha must be one of 0.01, 0.05, 0.10")
        z_alpha = common[alpha]
    z = effect / se
    # power = P(Z > z_alpha - z) + P(Z < -z_alpha - z)
    from math import erf, sqrt
    def cdf(x: float) -> float:
        return 0.5 * (1 + erf(x / sqrt(2)))
    return cdf(-z_alpha + z) + cdf(-z_alpha - z)


def leakage_check(train_ids: list[str], test_ids: list[str]) -> dict:
    train = set(train_ids)
    test = set(test_ids)
    overlap = sorted(train & test)
    return {"ok": len(overlap) == 0, "overlap": overlap, "train_n": len(train), "test_n": len(test)}


@dataclass(frozen=True)
class ReplicationResult:
    original_effect: float
    replicated_effect: float
    original_positive: bool
    replicated_positive: bool
    same_direction: bool
    replicated: bool


def replication_check(original_effect: float, replicated_effect: float, threshold: float = 0.0) -> ReplicationResult:
    op = original_effect > threshold
    rp = replicated_effect > threshold
    same = (original_effect == 0 and replicated_effect == 0) or (original_effect * replicated_effect > 0)
    return ReplicationResult(original_effect, replicated_effect, op, rp, same, op == rp and same)


def negative_result(effect: float, p_value: float, alpha: float = 0.05) -> dict:
    return {
        "status": "negative" if p_value >= alpha else "positive",
        "effect": effect,
        "p_value": p_value,
        "alpha": alpha,
        "reportable": True,
    }
