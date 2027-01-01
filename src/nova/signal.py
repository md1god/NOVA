"""Deterministic, bounded finite-impulse-response and DFT signal helpers.

This is a library-layer slice. It does not register Core operations and does not
implement a streaming audio/device API. DFT/IDFT are bounded O(n^2) reference
transforms (complex spectrum as (real, imag) f64 pairs), not an FFT-optimized
backend.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from fractions import Fraction
from typing import Any, Literal

from .errors import ErrorCategory, ErrorCode, NovaError

MAX_SIGNAL_SAMPLES = 100_000
MAX_FIR_COEFFICIENTS = 65_536
MAX_FIR_WORK = 2_000_000
MAX_FIR_RESULT_SAMPLES = 165_536
MAX_DFT_SAMPLES = 4096
MAX_DFT_WORK = 16_777_216

BoundaryMode = Literal["full", "same", "valid"]


def _fail(where: str, message: str, *, resource: bool = False) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.LIMIT_EXCEEDED if resource else ErrorCode.INVALID_INPUT,
        category=ErrorCategory.RESOURCE if resource else ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _as_f64_fraction(value: Any, where: str) -> Fraction:
    if type(value) not in (int, float):
        _fail(where, "must be a finite f64 value (booleans are not numbers).")
    try:
        rounded = float(value)
    except (OverflowError, ValueError):
        _fail(where, "cannot be represented as finite f64.")
    if not math.isfinite(rounded):
        _fail(where, "must be finite.")
    return Fraction.from_float(rounded)


def _to_f64(value: Fraction, where: str) -> float:
    try:
        rounded = float(value)
    except OverflowError:
        _fail(where, "result is outside the finite f64 range.")
    if not math.isfinite(rounded):
        _fail(where, "result is outside the finite f64 range.")
    if value and rounded == 0.0:
        _fail(where, "non-zero result underflows the f64 range.")
    return rounded


def _values(values: Any, where: str, *, maximum: int) -> tuple[Fraction, ...]:
    if not isinstance(values, (list, tuple)):
        _fail(where, "must be a list or tuple; iterators are not accepted.")
    if not values:
        _fail(where, "must not be empty.")
    if len(values) > maximum:
        _fail(where, f"length exceeds the limit of {maximum}.", resource=True)
    return tuple(_as_f64_fraction(value, f"{where}[{index}]") for index, value in enumerate(values))


def fir_filter(
    samples: Sequence[int | float],
    coefficients: Sequence[int | float],
    *,
    mode: BoundaryMode = "full",
) -> tuple[float, ...]:
    """Apply direct-form FIR convolution using exact binary-rational accumulation.

    Boundary conventions:
    - full: all zero-extended convolution positions (n + m - 1 outputs);
    - same: n outputs, center-cropped from full starting at floor((m - 1) / 2);
    - valid: positions with complete overlap only (max(n - m + 1, 0) outputs).

    Samples and coefficients are first rounded to f64 and then treated as exact
    binary rationals for accumulation; each output is rounded once to f64.
    """
    if mode not in ("full", "same", "valid"):
        _fail("mode", "must be exactly 'full', 'same', or 'valid'.")
    signal = _values(samples, "samples", maximum=MAX_SIGNAL_SAMPLES)
    kernel = _values(coefficients, "coefficients", maximum=MAX_FIR_COEFFICIENTS)
    work = len(signal) * len(kernel)
    if work > MAX_FIR_WORK:
        _fail(
            "fir_filter",
            f"work estimate {work} exceeds the limit of {MAX_FIR_WORK}.",
            resource=True,
        )

    signal_length = len(signal)
    kernel_length = len(kernel)
    full_length = signal_length + kernel_length - 1
    if full_length > MAX_FIR_RESULT_SAMPLES:
        _fail(
            "fir_filter",
            f"result length {full_length} exceeds the limit of {MAX_FIR_RESULT_SAMPLES}.",
            resource=True,
        )

    if mode == "full":
        first_output, output_count = 0, full_length
    elif mode == "same":
        first_output, output_count = (kernel_length - 1) // 2, signal_length
    else:
        first_output = kernel_length - 1
        output_count = max(0, signal_length - kernel_length + 1)

    result: list[float] = []
    for output_index in range(first_output, first_output + output_count):
        start = max(0, output_index - (kernel_length - 1))
        stop = min(signal_length - 1, output_index)
        total = Fraction(0)
        for signal_index in range(start, stop + 1):
            coefficient_index = output_index - signal_index
            total += signal[signal_index] * kernel[coefficient_index]
        result.append(_to_f64(total, f"fir_filter.result[{len(result)}]"))
    return tuple(result)


def moving_average(
    samples: Sequence[int | float],
    window: int,
    *,
    mode: BoundaryMode = "same",
) -> tuple[float, ...]:
    """Convenience FIR moving average with a uniform f64 coefficient vector."""
    if type(window) is not int or not 1 <= window <= MAX_FIR_COEFFICIENTS:
        _fail("window", f"must be a positive integer up to {MAX_FIR_COEFFICIENTS}.")
    coefficient = 1.0 / window
    if not math.isfinite(coefficient) or coefficient == 0.0:
        _fail("window", "cannot produce a finite, non-zero f64 coefficient.")
    return fir_filter(samples, (coefficient,) * window, mode=mode)

def _complex_values(values: Any, where: str) -> tuple[tuple[Fraction, Fraction], ...]:
    if not isinstance(values, (list, tuple)):
        _fail(where, "must be a list or tuple; iterators are not accepted.")
    if not values:
        _fail(where, "must not be empty.")
    if len(values) > MAX_DFT_SAMPLES:
        _fail(where, f"length exceeds the limit of {MAX_DFT_SAMPLES}.", resource=True)
    out: list[tuple[Fraction, Fraction]] = []
    for index, item in enumerate(values):
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            _fail(f"{where}[{index}]", "must be a [real, imag] pair.")
        out.append((
            _as_f64_fraction(item[0], f"{where}[{index}].real"),
            _as_f64_fraction(item[1], f"{where}[{index}].imag"),
        ))
    return tuple(out)


def dft(samples: Sequence[int | float]) -> tuple[tuple[float, float], ...]:
    """Bounded DFT producing complex spectrum as (real, imag) f64 pairs.

    Deterministic reference transform: direct O(n^2) formula, f64-rounded inputs
    and f64-rounded outputs. Not an FFT-optimized backend.
    """
    signal = _values(samples, "samples", maximum=MAX_DFT_SAMPLES)
    n = len(signal)
    work = n * n
    if work > MAX_DFT_WORK:
        _fail("dft", f"work estimate {work} exceeds the limit of {MAX_DFT_WORK}.", resource=True)
    out: list[tuple[float, float]] = []
    for k in range(n):
        re = Fraction(0)
        im = Fraction(0)
        for t, x in enumerate(signal):
            angle = -2.0 * math.pi * k * t / n
            c = _as_f64_fraction(math.cos(angle), f"dft.cos[{k},{t}]")
            s_ = _as_f64_fraction(math.sin(angle), f"dft.sin[{k},{t}]")
            re += x * c
            im += x * s_
        out.append((_to_f64(re, f"dft[{k}].real"), _to_f64(im, f"dft[{k}].imag")))
    return tuple(out)


def idft(spectrum: Sequence[Sequence[int | float]]) -> tuple[tuple[float, float], ...]:
    """Bounded inverse DFT from (real, imag) pairs.

    Returns (real, imag) f64 pairs; callers expecting real signals should check
    imag residuals. Not an FFT-optimized backend.
    """
    spec = _complex_values(spectrum, "spectrum")
    n = len(spec)
    work = n * n
    if work > MAX_DFT_WORK:
        _fail("idft", f"work estimate {work} exceeds the limit of {MAX_DFT_WORK}.", resource=True)
    out: list[tuple[float, float]] = []
    for t in range(n):
        re = Fraction(0)
        im = Fraction(0)
        for k, (xr, xi) in enumerate(spec):
            angle = 2.0 * math.pi * k * t / n
            c = _as_f64_fraction(math.cos(angle), f"idft.cos[{t},{k}]")
            s_ = _as_f64_fraction(math.sin(angle), f"idft.sin[{t},{k}]")
            re += xr * c - xi * s_
            im += xr * s_ + xi * c
        inv = Fraction(1, n)
        out.append((_to_f64(re * inv, f"idft[{t}].real"), _to_f64(im * inv, f"idft[{t}].imag")))
    return tuple(out)
