#!/usr/bin/env python3
"""Independent exact-rational oracle for NOVA's bounded f64 matrix operations.

This module deliberately imports no NOVA implementation. It models the contract:
each scalar product rounds to binary64, then each output cell is the correctly
rounded exact sum of those already-rounded products.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Sequence


def _positive_shape(rows: int, columns: int) -> int:
    if type(rows) is not int or type(columns) is not int or rows < 1 or columns < 1:
        raise ValueError("dimensions must be positive integers")
    return rows * columns


def _finite(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("non-finite binary64 value")
    return value


def transpose_reference(data: Sequence[float], rows: int, columns: int) -> tuple[float, ...]:
    cells = _positive_shape(rows, columns)
    if len(data) != cells:
        raise ValueError("shape/data length mismatch")
    out = [0.0] * cells
    for row in range(rows):
        for column in range(columns):
            out[column * rows + row] = _finite(float(data[row * columns + column]))
    return tuple(out)


def matmul_reference(
    left: Sequence[float], right: Sequence[float], rows: int, inner: int, columns: int,
) -> tuple[float, ...]:
    left_cells = _positive_shape(rows, inner)
    right_cells = _positive_shape(inner, columns)
    _positive_shape(rows, columns)
    if len(left) != left_cells or len(right) != right_cells:
        raise ValueError("shape/data length mismatch")
    out = []
    for row in range(rows):
        for column in range(columns):
            exact_sum = Fraction(0)
            for k in range(inner):
                a = _finite(float(left[row * inner + k]))
                b = _finite(float(right[k * columns + column]))
                # Round each exact product to binary64 before accumulating.
                try:
                    product = _finite(float(Fraction.from_float(a) * Fraction.from_float(b)))
                except OverflowError:
                    raise ValueError("non-finite binary64 product") from None
                exact_sum += Fraction.from_float(product)
            try:
                rounded_sum = float(exact_sum)
            except OverflowError:
                raise ValueError("non-finite binary64 sum") from None
            out.append(_finite(rounded_sum))
    return tuple(out)


def self_check() -> bool:
    if transpose_reference([1, 2, 3, 4, 5, 6], 2, 3) != (1, 4, 2, 5, 3, 6):
        return False
    if matmul_reference([1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], 2, 3, 2) != (
        58.0, 64.0, 139.0, 154.0
    ):
        return False
    if matmul_reference([1e16, 1.0, -1e16], [1.0, 1.0, 1.0], 1, 3, 1) != (1.0,):
        return False
    if matmul_reference([1e308, 1e308, -1e308], [1.0, 1.0, 1.0], 1, 3, 1) != (1e308,):
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(0 if self_check() else 1)
