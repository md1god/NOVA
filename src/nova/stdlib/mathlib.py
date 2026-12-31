from __future__ import annotations


def abs_i64(x: int) -> int:
    if not isinstance(x, int) or isinstance(x, bool):
        raise TypeError('int required')
    return -x if x < 0 else x


def clamp_i64(x: int, lo: int, hi: int) -> int:
    for v in (x, lo, hi):
        if not isinstance(v, int) or isinstance(v, bool):
            raise TypeError('int required')
    if lo > hi:
        raise ValueError('lo > hi')
    return lo if x < lo else hi if x > hi else x


def gcd_i64(a: int, b: int) -> int:
    for v in (a, b):
        if not isinstance(v, int) or isinstance(v, bool):
            raise TypeError('int required')
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a
