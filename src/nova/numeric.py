"""NOVA-Science numeric extension: f64, f64[] arrays, statistics, seeded permutation tests.

Everything here is *specified*, not incidental, so that two independent implementations can agree:

* ``f64`` is IEEE-754 binary64. Only correctly rounded primitives are used (+ - * / sqrt) and no
  transcendental functions, so results are bit-identical on every conforming platform.
* Any non-finite result (overflow, 0/0, x/0, sqrt of a negative) is an error, never NaN/Inf.
* Sums use ``math.fsum`` (exactly rounded, independent of order). Means keep their ordinary path
  when safe, then use an exact rational fallback if an intermediate sum overflows. Variance and
  standard deviation use scaled fallbacks when squared deviations or variance representation overflow
  or underflow.
* Randomness is SplitMix64 seeded by an i32 (reduced mod 2^64), with unbiased rejection sampling
  and Fisher-Yates shuffling; the stream is part of the language contract.
* Resampling tests return the add-one p-value (1 + count) / (B + 1), two-sided, with a fixed
  relative tie tolerance that errs on the conservative side.
* Fisher exact 2x2 uses the probability<=observed-probability two-sided convention with exact integer
  arithmetic (no transcendental functions).
"""
from __future__ import annotations

import math
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any, Sequence

from . import tensor
from .errors import ErrorCategory, ErrorCode, NovaError

SCALAR_TYPES = ("f64",)
ARRAY_TYPE = "f64[]"
MASK64 = (1 << 64) - 1
TIE_RTOL = 1e-12  # |stat_b| >= |stat_obs| * (1 - TIE_RTOL) counts as "at least as extreme"

# op -> (input names, input types, output type). All pure and deterministic.
NUM_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "core.i32.to_f64": (("value",), ("i32",), "f64"),
    "core.f64.add": (("left", "right"), ("f64", "f64"), "f64"),
    "core.f64.sub": (("left", "right"), ("f64", "f64"), "f64"),
    "core.f64.mul": (("left", "right"), ("f64", "f64"), "f64"),
    "core.f64.div": (("left", "right"), ("f64", "f64"), "f64"),
    "core.f64.neg": (("value",), ("f64",), "f64"),
    "core.f64.abs": (("value",), ("f64",), "f64"),
    "core.f64.sqrt": (("value",), ("f64",), "f64"),
    "core.f64.eq": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64.ne": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64.lt": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64.le": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64.gt": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64.ge": (("left", "right"), ("f64", "f64"), "bool"),
    "core.f64a.len": (("array",), ("f64[]",), "i32"),
    "core.f64a.get": (("array", "index"), ("f64[]", "i32"), "f64"),
    "core.f64a.append": (("array", "value"), ("f64[]", "f64"), "f64[]"),
    "core.f64a.sum": (("array",), ("f64[]",), "f64"),
    "core.f64a.mean": (("array",), ("f64[]",), "f64"),
    "core.f64a.var.sample": (("array",), ("f64[]",), "f64"),
    "core.f64a.std.sample": (("array",), ("f64[]",), "f64"),
    "core.f64a.min": (("array",), ("f64[]",), "f64"),
    "core.f64a.max": (("array",), ("f64[]",), "f64"),
    "core.f64a.dot": (("left", "right"), ("f64[]", "f64[]"), "f64"),
    "core.f64m.transpose": (("matrix", "rows", "columns"), ("f64[]", "i32", "i32"), "f64[]"),
    "core.f64m.matmul": (("left", "right", "rows", "inner", "columns"), ("f64[]", "f64[]", "i32", "i32", "i32"), "f64[]"),
    "core.f64a.corr.pearson": (("x", "y"), ("f64[]", "f64[]"), "f64"),
    "core.bool.assert": (("condition",), ("bool",), "bool"),
    "core.stats.permutation_test.corr": (
        ("x", "y", "permutations", "seed"), ("f64[]", "f64[]", "i32", "i32"), "f64"),
    "core.stats.permutation_test.mean_diff": (
        ("x", "y", "permutations", "seed"), ("f64[]", "f64[]", "i32", "i32"), "f64"),
    "core.stats.cohens_d": (("x", "y"), ("f64[]", "f64[]"), "f64"),
    "core.stats.bootstrap_ci.mean": (
        ("x", "resamples", "seed", "alpha"), ("f64[]", "i32", "i32", "f64"), "f64[]"),
    "core.stats.bootstrap_ci.corr": (
        ("x", "y", "resamples", "seed", "alpha"), ("f64[]", "f64[]", "i32", "i32", "f64"), "f64[]"),
    "core.stats.bootstrap_ci.mean_diff": (
        ("x", "y", "resamples", "seed", "alpha"), ("f64[]", "f64[]", "i32", "i32", "f64"), "f64[]"),
    "core.stats.p_adjust.bonferroni": (("p",), ("f64[]",), "f64[]"),
    "core.stats.p_adjust.bh": (("p",), ("f64[]",), "f64[]"),
    "core.stats.scan.corr.p": (("target", "matrix", "columns", "permutations", "seed"),
                               ("f64[]", "f64[]", "i32", "i32", "i32"), "f64[]"),
    "core.stats.scan.corr.r": (("target", "matrix", "columns"), ("f64[]", "f64[]", "i32"), "f64[]"),
    "core.f64a.rank": (("array",), ("f64[]",), "f64[]"),
    "core.f64a.corr.spearman": (("x", "y"), ("f64[]", "f64[]"), "f64"),
    "core.stats.permutation_test.spearman": (
        ("x", "y", "permutations", "seed"), ("f64[]", "f64[]", "i32", "i32"), "f64"),
    "core.stats.scan.spearman.p": (("target", "matrix", "columns", "permutations", "seed"),
                                   ("f64[]", "f64[]", "i32", "i32", "i32"), "f64[]"),
    "core.stats.scan.spearman.r": (("target", "matrix", "columns"), ("f64[]", "f64[]", "i32"), "f64[]"),
    "core.stats.fisher_exact": (("a", "b", "c", "d"), ("i32", "i32", "i32", "i32"), "f64"),
    "core.stats.chi_square": (("a", "b", "c", "d"), ("i32", "i32", "i32", "i32"), "f64"),
    "core.stats.power.two_proportion": (
        ("control_probability", "treatment_probability", "sample_size", "simulations", "seed", "alpha"),
        ("f64", "f64", "i32", "i32", "i32", "f64"), "f64"),
    "core.stats.mde.two_proportion": (
        ("control_probability", "target_power", "sample_size", "simulations", "seed", "alpha"),
        ("f64", "f64", "i32", "i32", "i32", "f64"), "f64"),
    "core.stats.bootstrap_ci.median": (
        ("x", "resamples", "seed", "alpha"), ("f64[]", "i32", "i32", "f64"), "f64[]"),
    "core.stats.confirm.bh": (("p_discovery", "effect_discovery", "p_holdout", "effect_holdout", "alpha"),
                              ("f64[]", "f64[]", "f64[]", "f64[]", "f64"), "f64[]"),
    "core.stats.split.discovery": (("x", "holdout_percent", "seed"), ("f64[]", "i32", "i32"), "f64[]"),
    "core.stats.split.holdout": (("x", "holdout_percent", "seed"), ("f64[]", "i32", "i32"), "f64[]"),
}

# Typed stream/tensor operations (X-3, docs/design/core-tensor-ops.md). ``tensor`` is a run-time-only
# f64 value with an explicit shape; shapes and indices are integral f64[] values.
NUM_OPS.update({
    "core.stream.f64.window.mean": (("series", "window", "step"), ("f64[]", "i32", "i32"), "f64[]"),
    "core.stream.f64.window.sum": (("series", "window", "step"), ("f64[]", "i32", "i32"), "f64[]"),
    "core.tensor.f64.reshape": (("array", "shape"), ("f64[]", "f64[]"), "tensor"),
    "core.tensor.f64.shape": (("tensor",), ("tensor",), "f64[]"),
    "core.tensor.f64.flatten": (("tensor",), ("tensor",), "f64[]"),
    "core.tensor.f64.index": (("tensor", "indices"), ("tensor", "f64[]"), "f64"),
})
MAX_WINDOW_WORK = 20_000_000  # windows x window length


class TensorValue(tuple):
    """Immutable row-major f64 cells plus a shape."""

    def __new__(cls, data: Any, shape: tuple[int, ...]) -> "TensorValue":
        value = super().__new__(cls, data)
        value.shape = shape
        return value


def _integers(values: Sequence[float], where: str) -> list[int]:
    if len(values) > tensor.MAX_RANK or any(not v.is_integer() for v in values):
        raise NovaError(f"{where}: expected at most {tensor.MAX_RANK} whole numbers.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    return [int(v) for v in values]


def _evaluate_tensor(op: str, args: Sequence[Any], where: str, lim: Any) -> Any:
    cells = max(1, min(lim.max_array_length, tensor.MAX_TENSOR_CELLS))
    if op.startswith("core.stream."):
        series, window, step = args
        if 1 <= window <= len(series) and step >= 1:
            work = ((len(series) - window) // step + 1) * window
            if work > MAX_WINDOW_WORK:
                raise NovaError(f"{where}: window work {work} exceeds the limit of {MAX_WINDOW_WORK}.",
                                code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.VALIDATION)
        reducer = tensor.window_mean if op.endswith(".mean") else tensor.window_sum
        return tuple(reducer(list(series), window, step, max_cells=cells))
    if op == "core.tensor.f64.reshape":
        array, shape = args
        dims = tensor._shape(_integers(shape, f"{where}.shape"), cells, f"{where}.shape")
        if math.prod(dims) != len(array):
            raise NovaError(f"{where}: shape product must equal array length.",
                            code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
        return TensorValue(array, dims)
    value = args[0]
    if op == "core.tensor.f64.shape":
        return tuple(float(d) for d in value.shape)
    if op == "core.tensor.f64.flatten":
        return tuple(value)
    indices = _integers(args[1], f"{where}.indices")
    if len(indices) != len(value.shape) or any(not 0 <= i < d for i, d in zip(indices, value.shape)):
        raise NovaError(f"{where}: indices are outside the tensor shape {list(value.shape)}.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    offset = 0
    for i, dim in zip(indices, value.shape):
        offset = offset * dim + i
    return value[offset]


# Determinism / numerical tolerance policy (U13-6). This is descriptive metadata
# for the implemented numeric contract; it does not change execution semantics.
POLICY_FORMAT = "nova.determinism-policy/0.1"

_POLICY_BASE = {
    "determinism": "bit-identical",
    "number_format": "IEEE-754 binary64",
    "rounding": "roundTiesToEven (Python/host IEEE-754)",
    "nan_inf": "error (NovaError); never produced",
    "tolerance": {"kind": "exact-ulp", "ulp": 0},
}

_FAMILIES = {
    "f64_arith": {
        **_POLICY_BASE,
        "notes": "Correctly rounded binary64 primitive (+ - * /, unary neg/abs, sqrt). No transcendental functions.",
    },
    "f64_compare": {
        **_POLICY_BASE,
        "rounding": "none",
        "notes": "Exact IEEE-754 comparison on finite binary64 values; result is bool.",
    },
    "cast": {
        **_POLICY_BASE,
        "notes": "i32-to-f64 is exact for all i32 values.",
    },
    "array_structural": {
        "determinism": "bit-identical",
        "number_format": "structural/index only",
        "rounding": "none",
        "nan_inf": "error on invalid index/shape; no NaN/Inf",
        "tolerance": {"kind": "exact"},
        "notes": "Deterministic structural access; bounds/shape checked fail-closed.",
    },
    "sum_mean": {
        **_POLICY_BASE,
        "rounding": "exactly-rounded fsum; exact rational fallback when intermediate overflow occurs",
        "tolerance": {"kind": "exact-fsum-or-rational-fallback"},
        "notes": "Uses math.fsum (order-independent). Mean keeps ordinary path when safe, else exact rational fallback.",
    },
    "dot": {
        **_POLICY_BASE,
        "rounding": "exactly-rounded fsum of products",
        "tolerance": {"kind": "exact-fsum-products"},
        "notes": "Products are binary64; sum is math.fsum over products (order-independent).",
    },
    "variance_std": {
        **_POLICY_BASE,
        "rounding": "binary64 with scaled exact/rational fallbacks",
        "tolerance": {"kind": "scaled-fallback-binary64"},
        "notes": "Scaled variance/std fallbacks when squared deviations or variance representation overflow/underflow; non-finite result is error.",
    },
    "minmax": {
        **_POLICY_BASE,
        "rounding": "none",
        "tolerance": {"kind": "exact"},
        "notes": "Exact selection over finite binary64 inputs.",
    },
    "rank": {
        **_POLICY_BASE,
        "rounding": "binary64 average for ties",
        "tolerance": {"kind": "exact-average-rank"},
        "notes": "Average ranks; ties produce deterministic binary64 averages.",
    },
    "corr": {
        **_POLICY_BASE,
        "rounding": "binary64 with deterministic zero-variance handling",
        "tolerance": {"kind": "binary64-deterministic"},
        "notes": "Pearson/Spearman over finite binary64; constant-input edge cases follow explicit error/defined behavior.",
    },
    "permutation_test": {
        **_POLICY_BASE,
        "rounding": "binary64 statistic; add-one p-value is exact rational division in f64",
        "tolerance": {"kind": "pvalue-add-one", "tie_rtol": TIE_RTOL, "tie_rule": "abs(candidate) >= abs(observed)*(1-TIE_RTOL) counts as extreme (conservative)"},
        "notes": "Seeded SplitMix64 PRNG (i32 seed reduced mod 2^64), unbiased rejection sampling, Fisher-Yates. Add-one p-value (1+count)/(B+1).",
    },
    "bootstrap_ci": {
        **_POLICY_BASE,
        "rounding": "binary64 statistic; percentile index deterministic",
        "tolerance": {"kind": "percentile-index-deterministic"},
        "notes": "Seeded SplitMix64 resampling. Percentile CI uses deterministic index/interval rule; non-finite/stat errors fail closed.",
    },
    "p_adjust": {
        **_POLICY_BASE,
        "rounding": "binary64 arithmetic on p-values",
        "tolerance": {"kind": "binary64-deterministic"},
        "notes": "Bonferroni/BH adjustments are deterministic over finite input p-values; bounds/ordering checked.",
    },
    "scan": {
        **_POLICY_BASE,
        "rounding": "inherits correlation/permutation family",
        "tolerance": {"kind": "inherits-corr-or-permutation"},
        "notes": "Deterministic column-major scan; per-column statistic follows corr/permutation policy.",
    },
    "exact_count": {
        "determinism": "bit-identical",
        "number_format": "integer exact then binary64 result where applicable",
        "rounding": "exact integer arithmetic; final p-value as binary64 rational division",
        "nan_inf": "error (NovaError); never produced",
        "tolerance": {"kind": "exact-integer-or-rational"},
        "notes": "Fisher exact 2x2 and chi-square use exact integer/rational arithmetic; no transcendental functions.",
    },
    "simulation": {
        **_POLICY_BASE,
        "rounding": "binary64 simulation arithmetic",
        "tolerance": {"kind": "seeded-simulation-deterministic"},
        "notes": "Seeded SplitMix64 simulation; deterministic for same inputs/seed; not a statistical guarantee of power/MDE accuracy beyond the implemented estimator.",
    },
    "split_confirm": {
        **_POLICY_BASE,
        "rounding": "none / inherits component policy",
        "tolerance": {"kind": "exact-or-inherits"},
        "notes": "Deterministic split by seeded shuffle and holdout rule; confirm.bh inherits BH/p-value policy.",
    },
    "assertion": {
        "determinism": "bit-identical",
        "number_format": "bool",
        "rounding": "none",
        "nan_inf": "not applicable",
        "tolerance": {"kind": "exact"},
        "notes": "Assertion is deterministic; failure is an explicit error.",
    },
}

_OP_FAMILY = {}
for _op in NUM_OPS:
    if _op.startswith("core.tensor."):
        _OP_FAMILY[_op] = "array_structural"
    elif _op.startswith("core.stream."):
        _OP_FAMILY[_op] = "sum_mean"
    elif _op == "core.i32.to_f64":
        _OP_FAMILY[_op] = "cast"
    elif _op.startswith("core.f64.") and _op.split(".")[-1] in {"eq", "ne", "lt", "le", "gt", "ge"}:
        _OP_FAMILY[_op] = "f64_compare"
    elif _op.startswith("core.f64."):
        _OP_FAMILY[_op] = "f64_arith"
    elif _op == "core.f64m.matmul":
        _OP_FAMILY[_op] = "dot"
    elif _op in {"core.f64a.len", "core.f64a.get", "core.f64a.append", "core.f64m.transpose"}:
        _OP_FAMILY[_op] = "array_structural"
    elif _op in {"core.f64a.sum", "core.f64a.mean"}:
        _OP_FAMILY[_op] = "sum_mean"
    elif _op == "core.f64a.dot":
        _OP_FAMILY[_op] = "dot"
    elif _op in {"core.f64a.var.sample", "core.f64a.std.sample"}:
        _OP_FAMILY[_op] = "variance_std"
    elif _op in {"core.f64a.min", "core.f64a.max"}:
        _OP_FAMILY[_op] = "minmax"
    elif _op == "core.f64a.rank":
        _OP_FAMILY[_op] = "rank"
    elif _op in {"core.f64a.corr.pearson", "core.f64a.corr.spearman", "core.stats.cohens_d"}:
        _OP_FAMILY[_op] = "corr"
    elif _op.startswith("core.stats.permutation_test."):
        _OP_FAMILY[_op] = "permutation_test"
    elif _op.startswith("core.stats.bootstrap_ci."):
        _OP_FAMILY[_op] = "bootstrap_ci"
    elif _op.startswith("core.stats.p_adjust."):
        _OP_FAMILY[_op] = "p_adjust"
    elif _op.startswith("core.stats.scan.") and _op.endswith(".p"):
        _OP_FAMILY[_op] = "permutation_test"
    elif _op.startswith("core.stats.scan.") and _op.endswith(".r"):
        _OP_FAMILY[_op] = "scan"
    elif _op in {"core.stats.fisher_exact", "core.stats.chi_square"}:
        _OP_FAMILY[_op] = "exact_count"
    elif _op in {"core.stats.power.two_proportion", "core.stats.mde.two_proportion"}:
        _OP_FAMILY[_op] = "simulation"
    elif _op.startswith("core.stats.split.") or _op == "core.stats.confirm.bh":
        _OP_FAMILY[_op] = "split_confirm"
    elif _op == "core.bool.assert":
        _OP_FAMILY[_op] = "assertion"
    else:
        _OP_FAMILY[_op] = "f64_arith"

for _op in NUM_OPS:
    _OP_FAMILY.setdefault(_op, "f64_arith")


def operation_policy(op_name):
    '''Return the determinism/tolerance policy record for one numeric op.'''
    if op_name not in NUM_OPS:
        raise NovaError(f"Unknown numeric operation {op_name!r}.")
    family = _OP_FAMILY[op_name]
    return {"op": op_name, "family": family, **_FAMILIES[family]}


def determinism_policy():
    '''Return the machine-readable determinism/tolerance policy for numeric ops.'''
    return {
        "format": POLICY_FORMAT,
        "scope": "nova.numeric numeric-core operations (NUM_OPS) and seeded numeric primitives",
        "numeric_format": "IEEE-754 binary64 (f64); integer ranges as declared by op signatures",
        "nan_inf_policy": "Non-finite inputs/results are rejected as NovaError; NaN/Inf are never produced.",
        "prng": {
            "algorithm": "SplitMix64",
            "seed": "i32 input reduced mod 2^64",
            "sampling": "unbiased rejection sampling; Fisher-Yates shuffle",
            "determinism": "bit-identical stream for same seed",
        },
        "resampling": {
            "p_value": "add-one (1+count)/(B+1), two-sided",
            "tie_tolerance_rtol": TIE_RTOL,
            "tie_rule": "abs(candidate) >= abs(observed)*(1-TIE_RTOL) counts as extreme (conservative)",
        },
        "families": {name: dict(value) for name, value in _FAMILIES.items()},
        "operations": {op: operation_policy(op) for op in NUM_OPS},
    }

# ---------------------------------------------------------------- values -------------------

def _is_number(value: Any) -> bool:
    return type(value) in (int, float)


def to_f64(value: Any, where: str) -> float:
    """Convert an int/float to a finite binary64 (round-to-nearest-even for large ints)."""
    if not _is_number(value):
        raise NovaError(f"{where}: expected a finite number, got {repr(value)[:40]}.")
    try:
        result = float(value)
    except OverflowError:
        raise NovaError(f"{where}: number is too large for f64.") from None
    if not math.isfinite(result):
        raise NovaError(f"{where}: number must be finite.")
    return result


def to_array(value: Any, where: str, max_length: int) -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)):
        raise NovaError(f"{where}: expected an array of numbers.")
    if len(value) > max_length:
        raise NovaError(f"{where}: array of length {len(value)} exceeds the limit of {max_length}.")
    return tuple(to_f64(item, f"{where}[{i}]") for i, item in enumerate(value))


def normalize(value: Any, value_type: str, where: str, max_length: int) -> Any:
    """Normalize a constant or input of type f64 / f64[]; other types pass through."""
    if value_type == "f64":
        if type(value) is bool:
            raise NovaError(f"{where}: expected a finite number, got a bool.")
        return to_f64(value, where)
    if value_type == ARRAY_TYPE:
        return to_array(value, where, max_length)
    return value


def export(value: Any) -> Any:
    """Convert internal values to JSON-friendly results (arrays become lists)."""
    return list(value) if isinstance(value, tuple) else value


def _finite(value: float, where: str) -> float:
    if not math.isfinite(value):
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).")
    return value


# ---------------------------------------------------------------- randomness --------------

class SplitMix64:
    """SplitMix64 (Steele, Lea, Flood 2014). The stream is part of the NOVA contract."""

    def __init__(self, seed: int) -> None:
        self.state = seed & MASK64

    def next_u64(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        """Uniform integer in [0, n) by rejection sampling (no modulo bias)."""
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            x = self.next_u64()
            if x < limit:
                return x % n

    def shuffle(self, items: list) -> None:
        """Fisher-Yates, i from n-1 down to 1, swapping with j = below(i+1)."""
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]


# ---------------------------------------------------------------- statistics --------------

def _need(array: Sequence[float], minimum: int, what: str, where: str) -> None:
    if len(array) < minimum:
        raise NovaError(f"{where}: {what} needs at least {minimum} element(s), got {len(array)}.")


def _exact_mean(array: Sequence[float], where: str) -> float:
    """Round the exact arithmetic mean of binary64 inputs once, without an overflowing sum."""
    total_units = 0
    for value in array:
        numerator, denominator = value.as_integer_ratio()
        denominator_exponent = denominator.bit_length() - 1
        # Every finite binary64 value is an integer multiple of 2**-1074.
        total_units += numerator << (1074 - denominator_exponent)
    try:
        result = float(Fraction(total_units, len(array) << 1074))
    except OverflowError:
        raise NovaError(f"{where}: mean is not finite.") from None
    return _finite(result, where)


def mean(array: Sequence[float], where: str) -> float:
    _need(array, 1, "mean", where)
    try:
        result = math.fsum(array) / len(array)
        if math.isfinite(result):
            return result
    except (OverflowError, ValueError):
        # Preserve small residuals that scale-normalization could round to zero.
        pass
    return _exact_mean(array, where)


def _scaled_variance_parts(array: Sequence[float], where: str) -> tuple[float, float]:
    """Return (positive scale, sample variance of values divided by that scale)."""
    scale = max(abs(value) for value in array)
    if scale == 0.0:
        return 0.0, 0.0
    scaled = [value / scale for value in array]
    center = math.fsum(scaled) / len(scaled)
    variance = math.fsum((value - center) * (value - center) for value in scaled) / (len(scaled) - 1)
    return scale, _finite(variance, where)


def _scale_square(scale: float, factor: float, where: str) -> float:
    """Compute scale**2 * factor without overflowing an intermediate product."""
    if scale == 0.0 or factor == 0.0:
        return 0.0
    scale_mantissa, scale_exponent = math.frexp(scale)
    factor_mantissa, factor_exponent = math.frexp(factor)
    try:
        result = math.ldexp(scale_mantissa * scale_mantissa * factor_mantissa,
                            2 * scale_exponent + factor_exponent)
    except OverflowError:
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).") from None
    return _finite(result, where)


def _scale_sqrt(scale: float, factor: float, where: str) -> float:
    """Compute scale * sqrt(factor) without forming an overflowing/underflowing variance."""
    if scale == 0.0 or factor == 0.0:
        return 0.0
    mantissa, exponent = math.frexp(scale)
    try:
        result = math.ldexp(mantissa * math.sqrt(factor), exponent)
    except OverflowError:
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).") from None
    return _finite(result, where)


def var_sample(array: Sequence[float], where: str) -> float:
    _need(array, 2, "sample variance", where)
    try:
        center = mean(array, where)
        result = math.fsum((value - center) * (value - center) for value in array) / (len(array) - 1)
        if math.isfinite(result):
            return result
    except (OverflowError, ValueError):
        # Rescale below when centering or squaring exceeds binary64.
        pass
    scale, scaled_variance = _scaled_variance_parts(array, where)
    return _scale_square(scale, scaled_variance, where)


def std_sample(array: Sequence[float], where: str) -> float:
    _need(array, 2, "sample standard deviation", where)
    try:
        variance = var_sample(array, where)
        if variance >= sys.float_info.min:
            return math.sqrt(variance)
    except NovaError:
        # The variance itself may exceed f64 even though its square root is finite.
        pass
    scale, scaled_variance = _scaled_variance_parts(array, where)
    return _scale_sqrt(scale, scaled_variance, where)


def _corr_setup(x: Sequence[float], y: Sequence[float], where: str):
    if len(x) != len(y):
        raise NovaError(f"{where}: arrays must have equal length ({len(x)} vs {len(y)}).")
    _need(x, 3, "correlation", where)

    # Preserve the original arithmetic and rounding whenever every centered intermediate is safe.
    try:
        mx, my = math.fsum(x) / len(x), math.fsum(y) / len(y)
        xc, yc = [a - mx for a in x], [b - my for b in y]
        ssx = math.fsum(a * a for a in xc)
        ssy = math.fsum(b * b for b in yc)
        product = ssx * ssy
        if (ssx >= sys.float_info.min and ssy >= sys.float_info.min
                and math.isfinite(ssx) and math.isfinite(ssy)
                and product >= sys.float_info.min and math.isfinite(product)):
            den = math.sqrt(product)
            cross = math.fsum(a * b for a, b in zip(xc, yc))
            if den > 0.0 and math.isfinite(den) and math.isfinite(cross):
                return xc, yc, den
    except (OverflowError, ValueError):
        # Finite inputs can still overflow while summing or centering; retry after scaling.
        pass

    # Correlation is invariant under positive scaling of either input. Normalize first so
    # square sums, their product, and cross-products stay in a safe binary64 range.
    if not all(math.isfinite(value) for value in x) or not all(math.isfinite(value) for value in y):
        raise NovaError(f"{where}: correlation requires finite input values.")
    scale_x, scale_y = max(abs(value) for value in x), max(abs(value) for value in y)
    if scale_x == 0.0 or scale_y == 0.0:
        raise NovaError(f"{where}: correlation is undefined for a constant array (zero variance).")
    scaled_x = [value / scale_x for value in x]
    scaled_y = [value / scale_y for value in y]
    mean_x = math.fsum(scaled_x) / len(scaled_x)
    mean_y = math.fsum(scaled_y) / len(scaled_y)
    xc = [value - mean_x for value in scaled_x]
    yc = [value - mean_y for value in scaled_y]
    ssx = math.fsum(value * value for value in xc)
    ssy = math.fsum(value * value for value in yc)
    if ssx == 0.0 or ssy == 0.0:
        raise NovaError(f"{where}: correlation is undefined for a constant array (zero variance).")
    den = math.sqrt(ssx * ssy)
    if den == 0.0 or not math.isfinite(den):
        raise NovaError(f"{where}: scaled correlation denominator is not finite and positive.")
    return xc, yc, den


def _corr_value(xc: Sequence[float], yc: Sequence[float], den: float) -> float:
    r = math.fsum(a * b for a, b in zip(xc, yc)) / den
    return max(-1.0, min(1.0, r))  # rounding can overshoot by 1 ulp; r is mathematically in [-1, 1]


def corr_pearson(x: Sequence[float], y: Sequence[float], where: str) -> float:
    xc, yc, den = _corr_setup(x, y, where)
    return _corr_value(xc, yc, den)


def _check_resampling(b: int, n: int, where: str, lim: Any) -> None:
    if not 1 <= b <= lim.max_permutations:
        raise NovaError(f"{where}: permutations must be between 1 and {lim.max_permutations}, got {b}.")
    if b * n > lim.max_permutation_work:
        raise NovaError(f"{where}: permutations x length = {b * n} exceeds the work limit "
                        f"of {lim.max_permutation_work}.")


def split_part(x: Sequence[float], percent: int, seed: int, holdout: bool, where: str) -> tuple[float, ...]:
    """Seeded discovery/holdout split. The partition depends only on (length, percent, seed),
    so arrays of equal length are split identically. Holdout = the first floor(n*percent/100)
    positions of a SplitMix64 Fisher-Yates permutation of 0..n-1; both parts keep original order."""
    if not 1 <= percent <= 99:
        raise NovaError(f"{where}: holdout_percent must be between 1 and 99, got {percent}.")
    n = len(x)
    h = n * percent // 100
    if h < 1 or n - h < 1:
        raise NovaError(f"{where}: cannot split {n} element(s) at {percent}% into two non-empty parts.")
    order = list(range(n))
    SplitMix64(seed).shuffle(order)
    chosen = set(order[:h])
    return tuple(v for i, v in enumerate(x) if (i in chosen) == holdout)


def rank_average(x: Sequence[float], where: str) -> tuple[float, ...]:
    """1-based ranks; tied values share the mean of the ranks they span (exact in binary64)."""
    _need(x, 1, "rank", where)
    order = sorted(range(len(x)), key=lambda i: x[i])
    ranks = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        mean_rank = (i + j) / 2 + 1  # exact: a half-integer
        for t in range(i, j + 1):
            ranks[order[t]] = mean_rank
        i = j + 1
    return tuple(ranks)


def corr_spearman(x: Sequence[float], y: Sequence[float], where: str) -> float:
    if len(x) != len(y):
        raise NovaError(f"{where}: arrays must have equal length ({len(x)} vs {len(y)}).")
    return corr_pearson(rank_average(x, where), rank_average(y, where), where)


def permutation_spearman(x, y, b: int, seed: int, where: str, lim: Any) -> float:
    """Permuting y permutes its ranks, so this is the permutation test on the rank vectors."""
    if len(x) != len(y):
        raise NovaError(f"{where}: arrays must have equal length ({len(x)} vs {len(y)}).")
    return permutation_corr(rank_average(x, where), rank_average(y, where), b, seed, where, lim)


def _scan_columns(target: Sequence[float], matrix: Sequence[float], k: int, where: str) -> list[list[float]]:
    """Columns of a row-major flat matrix with ``len(target)`` rows and ``k`` columns."""
    n = len(target)
    if k < 1:
        raise NovaError(f"{where}: columns must be at least 1, got {k}.")
    # Every scan column is a correlation input, which needs at least three rows.
    # Check this before multiplying by k or constructing the column lists: when n == 0,
    # an empty matrix otherwise matches n * k for even an enormous positive k.
    if n < 3:
        raise NovaError(f"{where}: correlation scan needs at least 3 target rows, got {n}.")
    if len(matrix) != n * k:
        raise NovaError(f"{where}: matrix has {len(matrix)} element(s); expected rows x columns = {n} x {k}.")
    return [list(matrix[j::k]) for j in range(k)]


def scan_corr_r(target, matrix, k: int, where: str) -> tuple[float, ...]:
    return tuple(corr_pearson(col, target, where) for col in _scan_columns(target, matrix, k, where))


def scan_spearman_r(target, matrix, k: int, where: str) -> tuple[float, ...]:
    return tuple(corr_spearman(col, target, where) for col in _scan_columns(target, matrix, k, where))


def scan_spearman_p(target, matrix, k: int, b: int, seed: int, where: str, lim: Any) -> tuple[float, ...]:
    """As scan_corr_p, on ranks: column j is tested with seed + j."""
    cols = _scan_columns(target, matrix, k, where)
    _check_resampling(b, len(target), where, lim)
    if k * b * len(target) > lim.max_permutation_work:
        raise NovaError(f"{where}: columns x permutations x length = {k * b * len(target)} exceeds the work "
                        f"limit of {lim.max_permutation_work}.")
    ry = rank_average(target, where)
    return tuple(permutation_corr(rank_average(col, where), ry, b, seed + j, where, lim)
                 for j, col in enumerate(cols))


def scan_corr_p(target, matrix, k: int, b: int, seed: int, where: str, lim: Any) -> tuple[float, ...]:
    """Permutation p-value of every column against the target. Column j uses seed + j, so the
    family size k is explicit in the operation and total work k x permutations x rows is bounded."""
    cols = _scan_columns(target, matrix, k, where)
    _check_resampling(b, len(target), where, lim)
    if k * b * len(target) > lim.max_permutation_work:
        raise NovaError(f"{where}: columns x permutations x length = {k * b * len(target)} exceeds the work "
                        f"limit of {lim.max_permutation_work}.")
    return tuple(permutation_corr(col, target, b, seed + j, where, lim) for j, col in enumerate(cols))


def confirm_bh(pd: Sequence[float], ed: Sequence[float], ph: Sequence[float], eh: Sequence[float],
               alpha: float, where: str) -> tuple[float, ...]:
    """Discovery-then-confirmation over one family of candidates (same order in all four arrays).

    Selected = BH adjusted discovery p <= alpha. Confirmed (1.0) = selected AND the holdout
    p-value times the number selected (Bonferroni over the selection) <= alpha AND discovery and
    holdout effects are non-zero with the same sign. Everything else is 0.0.
    """
    k = len(pd)
    if not (k == len(ed) == len(ph) == len(eh)):
        raise NovaError(f"{where}: the four arrays must have equal length.")
    _need(pd, 1, "the family", where)
    if not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be in (0, 1), got {alpha}.")
    for name, values in (("p_discovery", pd), ("p_holdout", ph)):
        if any(not 0.0 <= v <= 1.0 for v in values):
            raise NovaError(f"{where}: {name} values must lie in [0, 1].")
    q = p_adjust_bh(pd, where)
    chosen = [i for i in range(k) if q[i] <= alpha]
    m = len(chosen)
    flags = [0.0] * k
    for i in chosen:
        same_sign = (ed[i] > 0 and eh[i] > 0) or (ed[i] < 0 and eh[i] < 0)
        if same_sign and ph[i] * m <= alpha:
            flags[i] = 1.0
    return tuple(flags)


def _at_least_as_extreme(candidate: float, observed: float) -> bool:
    return abs(candidate) >= abs(observed) * (1.0 - TIE_RTOL)


def permutation_corr(x, y, b: int, seed: int, where: str, lim: Any) -> float:
    xc, yc, den = _corr_setup(x, y, where)
    _check_resampling(b, len(x), where, lim)
    observed = _corr_value(xc, yc, den)
    rng, order, count = SplitMix64(seed), list(range(len(x))), 0
    for _ in range(b):
        rng.shuffle(order)
        if _at_least_as_extreme(_corr_value(xc, [yc[i] for i in order], den), observed):
            count += 1
    return (1 + count) / (b + 1)


def _mean_diff(values: Sequence[float], nx: int, where: str) -> float:
    return _finite(mean(values[:nx], where) - mean(values[nx:], where), where)


def permutation_mean_diff(x, y, b: int, seed: int, where: str, lim: Any) -> float:
    _need(x, 2, "mean-difference test (first sample)", where)
    _need(y, 2, "mean-difference test (second sample)", where)
    pooled = list(x) + list(y)
    _check_resampling(b, len(pooled), where, lim)
    observed = _mean_diff(pooled, len(x), where)
    rng, count = SplitMix64(seed), 0
    for _ in range(b):
        rng.shuffle(pooled)
        if _at_least_as_extreme(_mean_diff(pooled, len(x), where), observed):
            count += 1
    return (1 + count) / (b + 1)


def _cohens_d_scaled(x: Sequence[float], y: Sequence[float], where: str) -> float:
    """Compute Cohen's d in common scaled units when raw variances are not representable."""
    nx, ny = len(x), len(y)
    scale = max(max(abs(value) for value in x), max(abs(value) for value in y))
    if scale == 0.0:
        raise NovaError(f"{where}: Cohen's d is undefined when both samples have zero variance.")
    sx = [value / scale for value in x]
    sy = [value / scale for value in y]
    mean_x, mean_y = math.fsum(sx) / nx, math.fsum(sy) / ny
    variance_x = math.fsum((value - mean_x) * (value - mean_x) for value in sx) / (nx - 1)
    variance_y = math.fsum((value - mean_y) * (value - mean_y) for value in sy) / (ny - 1)
    pooled = ((nx - 1) * variance_x + (ny - 1) * variance_y) / (nx + ny - 2)
    if pooled == 0.0:
        raise NovaError(f"{where}: Cohen's d is undefined when both samples have zero variance.")
    return _finite((mean_x - mean_y) / math.sqrt(pooled), where)


def cohens_d(x: Sequence[float], y: Sequence[float], where: str) -> float:
    """Cohen's d with the pooled sample standard deviation: (mean(x)-mean(y)) / sqrt(pooled variance)."""
    _need(x, 2, "Cohen's d (first sample)", where)
    _need(y, 2, "Cohen's d (second sample)", where)
    nx, ny = len(x), len(y)
    degrees = nx + ny - 2
    try:
        variance_x, variance_y = var_sample(x, where), var_sample(y, where)
    except NovaError:
        # Standardized effect size can remain finite even when raw variances exceed f64.
        return _cohens_d_scaled(x, y, where)
    weighted_total = (nx - 1) * variance_x + (ny - 1) * variance_y
    if math.isfinite(weighted_total):
        # Keep the ordinary pooled-variance expression (and its rounding) for normal inputs.
        pooled = weighted_total / degrees
    else:
        # The weighted terms or their sum can overflow even when the pooled variance is finite.
        # Normalize first so the weighted average stays within the finite variance range.
        scale = max(variance_x, variance_y)
        if not math.isfinite(scale) or scale == 0.0:
            return _cohens_d_scaled(x, y, where)
        pooled = _finite(scale * math.fsum((
            ((nx - 1) / degrees) * (variance_x / scale),
            ((ny - 1) / degrees) * (variance_y / scale),
        )), where)
    if pooled < sys.float_info.min:
        # This also handles a positive variance that rounded down to zero.
        return _cohens_d_scaled(x, y, where)
    try:
        return _finite((mean(x, where) - mean(y, where)) / math.sqrt(pooled), where)
    except NovaError:
        return _cohens_d_scaled(x, y, where)


def bootstrap_ci_mean(x: Sequence[float], b: int, seed: int, alpha: float, where: str, lim: Any) -> tuple[float, float]:
    """Percentile bootstrap interval for the mean. Each resample draws n indices with ``below(n)``; the B
    resample means are sorted; with k = floor(alpha/2 * B) the interval is (sorted[k], sorted[B-1-k])."""
    _need(x, 2, "bootstrap", where)
    if not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be strictly between 0 and 1, got {alpha}.")
    _check_resampling(b, len(x), where, lim)
    rng, n = SplitMix64(seed), len(x)
    means = sorted(mean([x[rng.below(n)] for _ in range(n)], where) for _ in range(b))
    k = int(alpha / 2 * b)
    return (means[k], means[b - 1 - k])


def _percentile_interval(values: list[float], b: int, alpha: float) -> tuple[float, float]:
    values.sort()
    k = int(alpha / 2 * b)
    return (values[k], values[b - 1 - k])


def _check_contingency_2x2(a: int, b: int, c: int, d: int, where: str) -> tuple[int, int, int, int]:
    counts = (a, b, c, d)
    for name, value in zip(("a", "b", "c", "d"), counts):
        if type(value) is not int or not (0 <= value <= 2**31 - 1):
            raise NovaError(f"{where}: {name} must be a non-negative i32 count, got {value!r}.")
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    n = row1 + row2
    if row1 == 0 or row2 == 0 or col1 == 0 or col2 == 0:
        raise NovaError(f"{where}: every row and column total must be non-zero.")
    if n > 10_000:
        raise NovaError(f"{where}: total count {n} exceeds the 10000-cell limit for exact 2x2 tests.")
    return row1, row2, col1, col2


def _fisher_exact_probability(a: int, b: int, c: int, d: int, where: str) -> Fraction:
    """Return the exact probability-ordering two-sided Fisher p-value."""
    row1, row2, col1, _col2 = _check_contingency_2x2(a, b, c, d, where)
    n = row1 + row2
    lo = max(0, col1 - row2)
    hi = min(row1, col1)

    def prob(x: int) -> Fraction:
        return Fraction(math.comb(row1, x) * math.comb(row2, col1 - x), math.comb(n, col1))

    observed = prob(a)
    return sum((prob(x) for x in range(lo, hi + 1) if prob(x) <= observed), Fraction(0, 1))


def fisher_exact_2x2(a: int, b: int, c: int, d: int, where: str) -> float:
    """Two-sided Fisher exact test; exact probability is rounded once to binary64."""
    p = _fisher_exact_probability(a, b, c, d, where)
    p_float = float(p)
    if p > 0 and p_float == 0.0:
        raise NovaError(
            f"{where}: exact p-value {p} is positive but underflows to 0.0 in float64; "
            "refusing to return a misleading zero (use a smaller table or exact arithmetic)."
        )
    return p_float



# --- chi-square (df=1) p-value -----------------------------------------------------------
# Portable, deterministic, pure-Python algorithm (no math.erf/erfc/exp/log or other libm
# transcendentals). All arithmetic is stdlib Decimal/Fraction/integer + - * / sqrt.
#
# Statistic: Pearson chi-square for 2x2 table [[a,b],[c,d]], no continuity correction:
#   chi2 = n * (a*d - b*c)^2 / (r1*r2*c1*c2),  n=a+b+c+d, df=1.
#
# P-value: upper tail P(chi2(1) >= chi2_stat) = Q(1/2, x), x = chi2_stat/2,
# where Q is the regularized upper incomplete gamma Q(a,x) = Gamma(a,x)/Gamma(a).
#
# Algorithm (Numerical Recipes gser/gcf split, computed in Decimal):
#   - if x == 0: p = 1
#   - if x < a+1: series for P(a,x), return 1-P
#       P(a,x) = exp(-x) * x^a / Gamma(a) * sum_{n>=0} x^n / Π_{k=0}^{n}(a+k)
#   - else: modified Lentz continued fraction for Q(a,x)
#       Q(a,x) = exp(-x) * x^a / Gamma(a) * cf
#       cf = 1/(b0+ a1/(b1+ a2/(b2+ ...))),  b0=x+1-a, b_i=b0+2i, a_i = -i*(i-a)
#
# exp(-x) is computed by a pure-Decimal Taylor series with range reduction
# (exp(-x) = exp(-x/2^k)^(2^k)), no math.exp. sqrt uses the Decimal sqrt primitive
# (correctly-rounded primitive). Gamma(1/2)=sqrt(pi) with a fixed high-precision
# pi constant. Fixed Decimal precision (120 digits) and rounding make the result
# deterministic and identical across platforms; result is rounded once to binary64.
_CHI2_DECIMAL_PREC = 120
_PI_120 = Decimal("3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117067982148086513282306647")


def _decimal_exp_neg(x: Decimal) -> Decimal:
    """exp(-x) for x >= 0 using pure Decimal arithmetic (no math.exp).

    Range reduction: write x = m*ln2 + r is NOT used (ln2 would be transcendental).
    Instead use exp(-x) = (exp(-x/2^k))^(2^k) with k chosen so t=-x/2^k is small,
    then Taylor series exp(t)=sum t^n/n!. This uses only +-*/ on Decimal.
    """
    if x == 0:
        return Decimal(1)
    # choose k so that |x/2^k| < 1
    k = 0
    y = x
    while y > 1:
        y = y / 2
        k += 1
    t = -x / (Decimal(2) ** k)  # -y, in (-1, 0]
    # Taylor series for exp(t)
    term = Decimal(1)
    total = Decimal(1)
    n = 1
    while True:
        term = term * t / Decimal(n)
        new_total = total + term
        if new_total == total:
            break
        total = new_total
        n += 1
        if n > 5000:  # hard stop; unreachable at this precision
            break
    # square k times
    for _ in range(k):
        total = total * total
    return total


def _regularized_gamma_q_half(x: Decimal) -> Decimal:
    """Q(1/2, x) = P(chi2(1) >= 2x) for x >= 0, computed in Decimal.

    Pure-Decimal series / modified Lentz continued fraction. No libm transcendentals.
    """
    if x == 0:
        return Decimal(1)
    a = Decimal("0.5")
    sqrt_pi = _PI_120.sqrt()
    # factor = exp(-x) * x^a / Gamma(a) = exp(-x) * sqrt(x/pi)
    exp_neg_x = _decimal_exp_neg(x)
    sqrt_x = x.sqrt()
    factor = exp_neg_x * sqrt_x / sqrt_pi
    if factor == 0:
        # underflow in Decimal at this precision => p is effectively 0
        return Decimal(0)
    if x < a + 1:
        # Series for P(a,x), then Q = 1-P
        ap = a
        term = Decimal(1) / ap
        total = term
        n = 1
        while True:
            ap = ap + 1
            term = term * x / ap
            new_total = total + term
            if new_total == total:
                break
            total = new_total
            n += 1
            if n > 10000:
                break
        p_lower = factor * total
        q = Decimal(1) - p_lower
        if q < 0:
            q = Decimal(0)
        if q > 1:
            q = Decimal(1)
        return q
    # Modified Lentz continued fraction for Q(a,x)
    b = x + Decimal(1) - a  # x + 0.5
    tiny = Decimal("1e-60")
    c = Decimal("1e60")
    d = Decimal(1) / b
    h = d
    i = 1
    while True:
        an = Decimal(-i) * (Decimal(i) - a)
        b = b + 2
        d = an * d + b
        if d.copy_abs() < tiny:
            d = tiny
        c = b + an / c
        if c.copy_abs() < tiny:
            c = tiny
        d = Decimal(1) / d
        delta = d * c
        h = h * delta
        if (delta - Decimal(1)).copy_abs() <= Decimal("1e-" + str(_CHI2_DECIMAL_PREC - 10)):
            break
        i += 1
        if i > 20000:
            break
    q = factor * h
    if q < 0:
        q = Decimal(0)
    if q > 1:
        q = Decimal(1)
    return q


def chi_square_2x2(a: int, b: int, c: int, d: int, where: str) -> float:
    """Pearson chi-square p-value for a 2x2 table [[a,b],[c,d]], df=1.

    No continuity correction (Yates). Returns the upper-tail p-value
    P(chi2(1) >= statistic).

    The statistic is chi2 = n * (a*d - b*c)^2 / (r1*r2*c1*c2) where
    n=a+b+c+d and r1,r2,c1,c2 are row/column totals.

    The p-value is computed as Q(1/2, chi2/2) via a pure-Python Decimal
    series/modified-Lentz continued-fraction algorithm for the regularized
    upper incomplete gamma (no math.erf/erfc/exp/log or any libm
    transcendental). See _regularized_gamma_q_half / _decimal_exp_neg.
    Fixed 120-digit Decimal precision makes the result deterministic and
    identical across platforms; the final value is rounded once to binary64.

    Raises NovaError on invalid tables (negative/non-i32 counts, zero row or
    column total, or non-finite result).
    """
    for name, value in zip(("a", "b", "c", "d"), (a, b, c, d)):
        if type(value) is not int or not (0 <= value <= 2**31 - 1):
            raise NovaError(f"{where}: {name} must be a non-negative i32 count, got {value!r}.")
    row1, row2, col1, col2 = a + b, c + d, a + c, b + d
    n = row1 + row2
    if row1 == 0 or row2 == 0 or col1 == 0 or col2 == 0:
        raise NovaError(f"{where}: every row and column total must be non-zero.")
    # chi2 statistic as exact rational then float for the statistic value;
    # p-value computed from that deterministic statistic via Decimal.
    denom = row1 * row2 * col1 * col2
    numer = n * (a * d - b * c) * (a * d - b * c)
    # stat is a non-negative rational; convert deterministically.
    stat = float(Fraction(numer, denom))
    stat = _finite(stat, where)
    if stat == 0.0:
        return 1.0
    with localcontext() as ctx:
        ctx.prec = _CHI2_DECIMAL_PREC
        x = Decimal(numer) / (Decimal(2) * Decimal(denom))  # chi2/2, exact rational as Decimal
        q = _regularized_gamma_q_half(x)
    result = float(q)
    # Fail closed on numeric underflow: for any finite chi2 statistic > 0 the true
    # upper-tail p-value is mathematically > 0. A binary64 zero here means the
    # Decimal reference was positive but underflowed to 0.0 in float conversion (or
    # the Decimal computation underflowed), which would be a false zero.
    if result == 0.0:
        raise NovaError(
            f"{where}: chi-square p-value underflows to 0.0 in binary64 "
            f"(Decimal reference={q!s}); result is not representable without underflow.")
    return _finite(result, where)


def bootstrap_ci_corr(x, y, b: int, seed: int, alpha: float, where: str, lim: Any) -> tuple[float, float]:
    """Percentile bootstrap interval for Pearson r, resampling (x, y) pairs: each resample draws n pair
    indices with ``below(n)``. A resample with zero variance in either variable is an error (r undefined)."""
    _corr_setup(x, y, where)
    if not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be strictly between 0 and 1, got {alpha}.")
    _check_resampling(b, len(x), where, lim)
    rng, n, values = SplitMix64(seed), len(x), []
    for _ in range(b):
        idx = [rng.below(n) for _ in range(n)]
        values.append(corr_pearson([x[i] for i in idx], [y[i] for i in idx],
                                   f"{where} (a bootstrap resample)"))
    return _percentile_interval(values, b, alpha)


def bootstrap_ci_mean_diff(x, y, b: int, seed: int, alpha: float, where: str, lim: Any) -> tuple[float, float]:
    """Percentile bootstrap interval for mean(x) - mean(y), resampling each group independently:
    per resample, len(x) indices into x are drawn first, then len(y) indices into y."""
    _need(x, 2, "bootstrap (first sample)", where)
    _need(y, 2, "bootstrap (second sample)", where)
    if not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be strictly between 0 and 1, got {alpha}.")
    _check_resampling(b, len(x) + len(y), where, lim)
    rng, nx, ny, values = SplitMix64(seed), len(x), len(y), []
    for _ in range(b):
        mx = mean([x[rng.below(nx)] for _ in range(nx)], where)
        my = mean([y[rng.below(ny)] for _ in range(ny)], where)
        values.append(_finite(mx - my, where))
    return _percentile_interval(values, b, alpha)


def _median_midpoint(a: float, b: float) -> float:
    """Overflow-safe midpoint of two finite floats, preserving signed zero."""
    if a == 0.0 and b == 0.0:
        # +0.0 unless both are -0.0
        if math.copysign(1.0, a) < 0.0 and math.copysign(1.0, b) < 0.0:
            return -0.0
        return 0.0
    if a == b:
        return a
    # Mixed signs: sum cannot overflow.
    if (a < 0.0) != (b < 0.0):
        return (a + b) / 2.0
    # Same sign: avoid overflow by halving the difference.
    return a + (b - a) / 2.0


def bootstrap_ci_median(x: Sequence[float], b: int, seed: int, alpha: float, where: str, lim: Any) -> tuple[float, float]:
    """Percentile bootstrap interval for the median. Each resample draws n indices with below(n)."""
    _need(x, 1, "bootstrap median", where)
    if not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be strictly between 0 and 1, got {alpha}.")
    _check_resampling(b, len(x), where, lim)
    rng, n = SplitMix64(seed), len(x)
    values = []
    for _ in range(b):
        sample = sorted(x[rng.below(n)] for _ in range(n))
        mid = n // 2
        if n % 2 == 1:
            values.append(sample[mid])
        else:
            values.append(_finite(_median_midpoint(sample[mid - 1], sample[mid]), where))
    return _percentile_interval(values, b, alpha)


def _is_finite_input(value: int | float) -> bool:
    """Return False rather than leaking OverflowError for integers outside f64 range."""
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _check_power_inputs(control_probability: float, treatment_probability: float,
                         sample_size: int, simulations: int, alpha: float,
                         seed: int, where: str, lim: Any, work_multiplier: int = 1) -> None:
    for name, value in (("control_probability", control_probability),
                        ("treatment_probability", treatment_probability)):
        if type(value) not in (int, float) or not _is_finite_input(value) or not 0.0 <= value <= 1.0:
            raise NovaError(f"{where}: {name} must be a finite number in [0, 1], got {value!r}.")
    if type(seed) is not int or not -(2**31) <= seed <= 2**31 - 1:
        raise NovaError(f"{where}: seed must be a signed i32.")
    if type(sample_size) is not int or not 2 <= sample_size <= 1000:
        raise NovaError(f"{where}: sample_size must be an integer in [2, 1000].")
    if type(simulations) is not int or not 1 <= simulations <= lim.max_permutations:
        raise NovaError(f"{where}: simulations must be between 1 and {lim.max_permutations}.")
    if type(alpha) not in (int, float) or not _is_finite_input(alpha) or not 0.0 < alpha < 1.0:
        raise NovaError(f"{where}: alpha must be finite and strictly between 0 and 1.")
    work = work_multiplier * simulations * sample_size * 3
    if work > lim.max_permutation_work:
        raise NovaError(f"{where}: power simulation work {work} exceeds the limit of {lim.max_permutation_work}.")


def _power_two_proportion(control_probability: float, treatment_probability: float,
                          sample_size: int, simulations: int, seed: int,
                          alpha: float, where: str, lim: Any,
                          work_multiplier: int = 1) -> float:
    """Monte Carlo power for the two-sided Fisher exact test, equal group sizes.

    Bernoulli draws use the upper 53 bits of SplitMix64 words; this fixes the
    discrete uniform stream and makes the simulation reproducible cross-platform.
    The returned value is rejections / simulations, not a confidence bound.
    """
    _check_power_inputs(control_probability, treatment_probability, sample_size,
                        simulations, alpha, seed, where, lim, work_multiplier)
    control_cut = int(control_probability * (1 << 53))
    treatment_cut = int(treatment_probability * (1 << 53))
    rng = SplitMix64(seed)
    alpha_exact = Fraction.from_float(float(alpha))
    rejected = 0
    for _ in range(simulations):
        control_success = treatment_success = 0
        for _ in range(sample_size):
            control_success += (rng.next_u64() >> 11) < control_cut
        for _ in range(sample_size):
            treatment_success += (rng.next_u64() >> 11) < treatment_cut
        treatment_failure = sample_size - treatment_success
        control_failure = sample_size - control_success
        # Degenerate margins have no evidence against the null; the exact test is p=1.
        if (treatment_success + control_success == 0 or
                treatment_failure + control_failure == 0):
            p = 1.0
        else:
            p = _fisher_exact_probability(treatment_success, treatment_failure,
                                           control_success, control_failure, where)
        if p <= alpha_exact:
            rejected += 1
    return rejected / simulations


def power_two_proportion(control_probability: float, treatment_probability: float,
                         sample_size: int, simulations: int, seed: int,
                         alpha: float, where: str, lim: Any) -> float:
    """Seeded Monte Carlo power of the two-sided Fisher exact test for two proportions."""
    return _power_two_proportion(control_probability, treatment_probability,
                                 sample_size, simulations, seed, alpha, where, lim)


def mde_two_proportion(control_probability: float, target_power: float,
                       sample_size: int, simulations: int, seed: int,
                       alpha: float, where: str, lim: Any) -> float:
    """Bisection estimate of the positive increase over baseline reaching target power.

    A fixed SplitMix64 seed supplies common random numbers across the deterministic
    24-step bisection. The returned MDE has resolution (1-p0)/2**24.
    """
    if type(control_probability) not in (int, float) or not _is_finite_input(control_probability) or not 0.0 <= control_probability < 1.0:
        raise NovaError(f"{where}: control_probability must be finite and in [0, 1).")
    if type(target_power) not in (int, float) or not _is_finite_input(target_power) or not 0.0 < target_power < 1.0:
        raise NovaError(f"{where}: target_power must be finite and strictly between 0 and 1.")
    _check_power_inputs(control_probability, control_probability, sample_size,
                        simulations, alpha, seed, where, lim, 25)
    low, high = 0.0, 1.0 - control_probability
    if _power_two_proportion(control_probability, 1.0, sample_size, simulations,
                             seed, alpha, where, lim, 25) < target_power:
        raise NovaError(f"{where}: target power is not reached even at treatment probability 1.")
    for _ in range(24):
        middle = (low + high) / 2.0
        estimated = _power_two_proportion(control_probability,
                                          control_probability + middle,
                                          sample_size, simulations, seed, alpha,
                                          where, lim, 25)
        if estimated >= target_power:
            high = middle
        else:
            low = middle
    return high


def _check_p_values(p: Sequence[float], where: str) -> None:
    _need(p, 1, "p-value adjustment", where)
    for i, value in enumerate(p):
        if not 0.0 <= value <= 1.0:
            raise NovaError(f"{where}: p-value at index {i} is {value}; p-values must lie in [0, 1].")


def p_adjust_bonferroni(p: Sequence[float], where: str) -> tuple[float, ...]:
    _check_p_values(p, where)
    m = len(p)
    return tuple(min(1.0, v * m) for v in p)


def p_adjust_bh(p: Sequence[float], where: str) -> tuple[float, ...]:
    """Benjamini-Hochberg step-up FDR adjustment; ties ordered by index (stable)."""
    _check_p_values(p, where)
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i])
    adjusted = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, p[i] * m / rank)
        adjusted[i] = max(running, p[i])  # guard: (p*m)/rank can round 1 ulp below p when rank == m
    return tuple(adjusted)


def _matrix_cells(rows: int, columns: int, where: str, lim: Any) -> int:
    if type(rows) is not int or type(columns) is not int or rows < 1 or columns < 1:
        raise NovaError(f"{where}: matrix dimensions must be positive i32 integers.")
    cells = rows * columns
    if cells > lim.max_array_length:
        raise NovaError(f"{where}: matrix cell count {cells} exceeds the array limit of {lim.max_array_length}.")
    return cells


def _exact_f64_sum(values: Sequence[float], where: str) -> float:
    """Correctly round the exact sum of finite binary64 values using 2**-1074 units."""
    total_units = 0
    for value in values:
        numerator, denominator = value.as_integer_ratio()
        denominator_exponent = denominator.bit_length() - 1
        total_units += numerator << (1074 - denominator_exponent)
    try:
        result = float(Fraction(total_units, 1 << 1074))
    except OverflowError:
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).") from None
    return _finite(result, where)


def matrix_transpose(matrix: Sequence[float], rows: int, columns: int, where: str, lim: Any) -> tuple[float, ...]:
    """Transpose a row-major rows×columns matrix; each cell visit consumes one work unit."""
    cells = _matrix_cells(rows, columns, where, lim)
    if len(matrix) != cells:
        raise NovaError(f"{where}: matrix has {len(matrix)} element(s); expected rows x columns = {rows} x {columns}.")
    if cells > lim.max_matrix_work:
        raise NovaError(f"{where}: transpose work {cells} exceeds the matrix-work limit of {lim.max_matrix_work}.")
    result = [0.0] * cells
    for row in range(rows):
        for column in range(columns):
            result[column * rows + row] = matrix[row * columns + column]
    return tuple(result)


def matrix_matmul(
    left: Sequence[float], right: Sequence[float], rows: int, inner: int, columns: int,
    where: str, lim: Any,
) -> tuple[float, ...]:
    """Multiply row-major matrices; products round to f64 and each cell sums exact binary64 units."""
    left_cells = _matrix_cells(rows, inner, where, lim)
    right_cells = _matrix_cells(inner, columns, where, lim)
    output_cells = _matrix_cells(rows, columns, where, lim)
    if len(left) != left_cells:
        raise NovaError(f"{where}: left matrix has {len(left)} element(s); expected rows x inner = {rows} x {inner}.")
    if len(right) != right_cells:
        raise NovaError(f"{where}: right matrix has {len(right)} element(s); expected inner x columns = {inner} x {columns}.")
    work = rows * inner * columns
    if work > lim.max_matrix_work:
        raise NovaError(f"{where}: matrix multiplication work {work} exceeds the limit of {lim.max_matrix_work}.")
    result: list[float] = []
    for row in range(rows):
        left_offset = row * inner
        for column in range(columns):
            products = [
                _finite(left[left_offset + k] * right[k * columns + column], where)
                for k in range(inner)
            ]
            result.append(_exact_f64_sum(products, where))
    if len(result) != output_cells:
        raise NovaError(f"{where}: internal matrix result length mismatch.")
    return tuple(result)

def _f64_fraction(value: float, where: str) -> Fraction:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
        raise NovaError(f"{where}: expected finite f64.")
    return Fraction(float(value))


def _fraction_to_f64(value: Fraction, where: str) -> float:
    try:
        result = float(value)
    except OverflowError:
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).") from None
    return _finite(result, where)


def matrix_identity(size: int, where: str, lim: Any) -> tuple[float, ...]:
    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
        raise NovaError(f"{where}: identity size must be a positive integer.")
    cells = _matrix_cells(size, size, where, lim)
    out = [0.0] * cells
    for i in range(size):
        out[i * size + i] = 1.0
    return tuple(out)


def matrix_trace(matrix: Sequence[float], size: int, where: str, lim: Any) -> float:
    cells = _matrix_cells(size, size, where, lim)
    if len(matrix) != cells:
        raise NovaError(f"{where}: matrix has {len(matrix)} element(s); expected {size}x{size} = {cells}.")
    return _exact_f64_sum([matrix[i * size + i] for i in range(size)], where)


def matrix_scale(matrix: Sequence[float], scalar: float, rows: int, columns: int, where: str, lim: Any) -> tuple[float, ...]:
    cells = _matrix_cells(rows, columns, where, lim)
    if len(matrix) != cells:
        raise NovaError(f"{where}: matrix has {len(matrix)} element(s); expected rows x columns = {rows} x {columns}.")
    s = _f64_fraction(scalar, where)
    return tuple(_fraction_to_f64(_f64_fraction(v, where) * s, where) for v in matrix)


def matrix_add(left: Sequence[float], right: Sequence[float], rows: int, columns: int, where: str, lim: Any) -> tuple[float, ...]:
    cells = _matrix_cells(rows, columns, where, lim)
    if len(left) != cells or len(right) != cells:
        raise NovaError(f"{where}: matrix add expects two {rows}x{columns} matrices.")
    return tuple(_finite(float(left[i]) + float(right[i]), where) for i in range(cells))


def solve_linear_system(a: Sequence[float], b: Sequence[float], n: int, where: str, lim: Any) -> tuple[float, ...]:
    """Solve A*x=b for small square A using exact rational Gauss elimination, rounded once per output."""
    cells = _matrix_cells(n, n, where, lim)
    if n > 64:
        raise NovaError(f"{where}: linear system size {n} exceeds the supported bound of 64.")
    if len(a) != cells:
        raise NovaError(f"{where}: matrix has {len(a)} element(s); expected {n}x{n} = {cells}.")
    if len(b) != n:
        raise NovaError(f"{where}: vector has {len(b)} element(s); expected {n}.")
    m = [[_f64_fraction(a[r * n + c], where) for c in range(n)] + [_f64_fraction(b[r], where)] for r in range(n)]
    for i in range(n):
        pivot = None
        for r in range(i, n):
            if m[r][i] != 0:
                pivot = r
                break
        if pivot is None:
            raise NovaError(f"{where}: singular matrix.")
        if pivot != i:
            m[i], m[pivot] = m[pivot], m[i]
        pv = m[i][i]
        inv = Fraction(1, 1) / pv
        for c in range(i, n + 1):
            m[i][c] = m[i][c] * inv
        for r in range(n):
            if r == i or m[r][i] == 0:
                continue
            factor = m[r][i]
            if factor == 0:
                continue
            for c in range(i, n + 1):
                m[r][c] = m[r][c] - factor * m[i][c]
    return tuple(_fraction_to_f64(m[i][n], where) for i in range(n))



# ---------------------------------------------------------------- dispatcher --------------

def evaluate(op: str, args: Sequence[Any], where: str, lim: Any) -> Any:
    """Evaluate one numeric operation on already type-checked arguments."""
    try:
        return _evaluate(op, args, where, lim)
    except (OverflowError, ValueError):  # e.g. fsum intermediate overflow, inf - inf
        raise NovaError(f"{where}: floating-point result is not finite (overflow or invalid operation).") from None


def _evaluate(op: str, args: Sequence[Any], where: str, lim: Any) -> Any:
    if op.startswith(("core.tensor.", "core.stream.")):
        return _evaluate_tensor(op, args, where, lim)
    if op == "core.i32.to_f64":
        return float(args[0])
    if op.startswith("core.f64."):
        name = op[len("core.f64."):]
        a = args[0]
        if name == "neg":
            return -a
        if name == "abs":
            return abs(a)
        if name == "sqrt":
            if a < 0.0:
                raise NovaError(f"{where}: square root of a negative number.")
            return math.sqrt(a)
        b = args[1]
        if name == "add":
            return _finite(a + b, where)
        if name == "sub":
            return _finite(a - b, where)
        if name == "mul":
            return _finite(a * b, where)
        if name == "div":
            if b == 0.0:
                raise NovaError(f"{where}: division by zero.")
            return _finite(a / b, where)
        return {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[name]
    if op == "core.bool.assert":
        if not args[0]:
            raise NovaError(f"{where}: assertion failed.")
        return True
    if op == "core.f64a.len":
        return len(args[0])
    if op == "core.f64a.get":
        array, index = args
        if not 0 <= index < len(array):
            raise NovaError(f"{where}: index {index} out of range for array of length {len(array)}.")
        return array[index]
    if op == "core.f64a.append":
        if len(args[0]) + 1 > lim.max_array_length:
            raise NovaError(f"{where}: array would exceed the limit of {lim.max_array_length} elements.")
        return args[0] + (args[1],)
    if op == "core.f64a.sum":
        return _finite(math.fsum(args[0]), where)
    if op == "core.f64a.mean":
        return mean(args[0], where)
    if op == "core.f64a.var.sample":
        return var_sample(args[0], where)
    if op == "core.f64a.std.sample":
        return std_sample(args[0], where)
    if op in ("core.f64a.min", "core.f64a.max"):
        _need(args[0], 1, op.rsplit(".", 1)[1], where)
        return min(args[0]) if op.endswith("min") else max(args[0])
    if op == "core.f64a.dot":
        if len(args[0]) != len(args[1]):
            raise NovaError(f"{where}: arrays must have equal length ({len(args[0])} vs {len(args[1])}).")
        return _finite(math.fsum(a * b for a, b in zip(*args)), where)
    if op == "core.f64a.corr.pearson":
        return corr_pearson(args[0], args[1], where)
    if op == "core.stats.permutation_test.corr":
        return permutation_corr(*args, where, lim)
    if op == "core.stats.permutation_test.mean_diff":
        return permutation_mean_diff(*args, where, lim)
    if op == "core.stats.cohens_d":
        return cohens_d(args[0], args[1], where)
    if op == "core.stats.bootstrap_ci.corr":
        return bootstrap_ci_corr(*args, where, lim)
    if op == "core.stats.bootstrap_ci.mean_diff":
        return bootstrap_ci_mean_diff(*args, where, lim)
    if op == "core.stats.bootstrap_ci.mean":
        return bootstrap_ci_mean(args[0], args[1], args[2], args[3], where, lim)
    if op == "core.stats.bootstrap_ci.median":
        return bootstrap_ci_median(args[0], args[1], args[2], args[3], where, lim)
    if op == "core.stats.fisher_exact":
        return fisher_exact_2x2(args[0], args[1], args[2], args[3], where)
    if op == "core.stats.chi_square":
        return chi_square_2x2(args[0], args[1], args[2], args[3], where)
    if op == "core.f64m.transpose":
        return matrix_transpose(args[0], args[1], args[2], where, lim)
    if op == "core.f64m.matmul":
        return matrix_matmul(args[0], args[1], args[2], args[3], args[4], where, lim)
    if op == "core.stats.power.two_proportion":
        return power_two_proportion(*args, where, lim)
    if op == "core.stats.mde.two_proportion":
        return mde_two_proportion(*args, where, lim)
    if op == "core.stats.p_adjust.bonferroni":
        return p_adjust_bonferroni(args[0], where)
    if op == "core.f64a.rank":
        return rank_average(args[0], where)
    if op == "core.f64a.corr.spearman":
        return corr_spearman(args[0], args[1], where)
    if op == "core.stats.permutation_test.spearman":
        return permutation_spearman(*args, where, lim)
    if op == "core.stats.scan.spearman.r":
        return scan_spearman_r(*args, where)
    if op == "core.stats.scan.spearman.p":
        return scan_spearman_p(*args, where, lim)
    if op == "core.stats.scan.corr.r":
        return scan_corr_r(*args, where)
    if op == "core.stats.scan.corr.p":
        return scan_corr_p(*args, where, lim)
    if op == "core.stats.confirm.bh":
        return confirm_bh(*args, where)
    if op in ("core.stats.split.discovery", "core.stats.split.holdout"):
        return split_part(args[0], args[1], args[2], op.endswith("holdout"), where)
    if op == "core.stats.p_adjust.bh":
        return p_adjust_bh(args[0], where)
    raise NovaError(f"Unsupported operation {op!r}.")
