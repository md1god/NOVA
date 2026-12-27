"""NOVA units of measure and uncertainty library layer.

This module provides dimensional algebra, unit conversion, and uncertainty
propagation as a library layer per ADR-0016 (C3: Type universe and conversions).
Units and uncertainty are not core primitive types; they are composed on top
of the numeric core types (i32, i64, u64, f64).

Dimensional algebra tracks the fundamental dimensions of a value (e.g. length,
time, mass) and ensures that operations are dimensionally consistent. Unit
conversion converts between different representations of the same dimension.
Uncertainty propagation tracks measurement uncertainty through arithmetic
operations using standard first-order rules.

This is a library module; it is not registered as Core graph operations.
Unsupported/invalid operations fail closed with NovaError.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError

_DIMENSION_SYMBOLS: tuple[str, ...] = (
    "length",
    "time",
    "mass",
    "temperature",
    "current",
    "amount",
    "luminous_intensity",
)
_DIMENSION_ALIASES = {"luminosity": "luminous_intensity"}  # the name used before


def _validation(message: str, *, code: str = ErrorCode.INVALID_INPUT) -> NovaError:
    return NovaError(message, code=code, category=ErrorCategory.VALIDATION)


def _execution(message: str, *, code: str = ErrorCode.DIVIDE_BY_ZERO) -> NovaError:
    return NovaError(message, code=code, category=ErrorCategory.EXECUTION)


def _to_float(exact: Fraction, where: str) -> float:
    """Round an exact result once; refuse what f64 cannot hold."""
    try:
        result = float(exact)
    except OverflowError as exc:
        raise _validation(f"{where} is too large for f64") from exc
    if exact and not result:
        raise _validation(f"{where} is too small for f64")
    return result


def _sigma(first: Fraction, second: Fraction) -> float:
    """sqrt(first**2 + second**2) without overflowing or silently losing it."""
    try:
        result = math.hypot(float(first), float(second))
    except OverflowError as exc:
        raise _validation("uncertainty is too large for f64") from exc
    if not math.isfinite(result) or (not result and (first or second)):
        raise _validation("uncertainty is outside the range of f64")
    return result


class _Immutable:
    """Values are compared and hashed, so they never change after creation."""

    __slots__ = ()

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable")


class Dimension(_Immutable):
    """Dimensional exponents over the seven SI base dimensions."""

    __slots__ = ("_exponents",)

    def __init__(self, exponents: dict[str, int] | None = None) -> None:
        if exponents is not None and not isinstance(exponents, Mapping):
            raise _validation("dimension exponents must be a mapping")
        normalized: dict[str, int] = {}
        for name, value in (exponents or {}).items():
            if not isinstance(name, str):
                raise _validation("dimension names must be strings")
            key = _DIMENSION_ALIASES.get(name, name)
            if key not in _DIMENSION_SYMBOLS or key in normalized:
                raise _validation(f"unknown or repeated dimension {name!r}")
            if isinstance(value, bool) or not isinstance(value, int):
                raise _validation(f"dimension exponent for {name!r} must be int")
            normalized[key] = value
        # A frozen object containing a mutable dict is not actually immutable:
        # callers could mutate its hash/equality state through the private slot.
        object.__setattr__(self, "_exponents", MappingProxyType(
            {k: v for k, v in normalized.items() if v}
        ))

    def __reduce__(self):
        return (Dimension, (self.exponents,))

    @property
    def exponents(self) -> dict[str, int]:
        return dict(self._exponents)

    def is_dimensionless(self) -> bool:
        return not self._exponents

    def __mul__(self, other: Any) -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented
        out: dict[str, int] = {}
        for dim in _DIMENSION_SYMBOLS:
            value = self._exponents.get(dim, 0) + other._exponents.get(dim, 0)
            if value != 0:
                out[dim] = value
        return Dimension(out)

    def __truediv__(self, other: Any) -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented
        out: dict[str, int] = {}
        for dim in _DIMENSION_SYMBOLS:
            value = self._exponents.get(dim, 0) - other._exponents.get(dim, 0)
            if value != 0:
                out[dim] = value
        return Dimension(out)

    def __pow__(self, power: int) -> "Dimension":
        if isinstance(power, bool) or not isinstance(power, int):
            return NotImplemented
        return Dimension({dim: exp * power for dim, exp in self._exponents.items()})

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Dimension):
            return NotImplemented
        return self._exponents == other._exponents

    def __hash__(self) -> int:
        return hash(tuple(sorted(self._exponents.items())))

    def is_consistent_with(self, other: "Dimension") -> bool:
        return self == other

    def __repr__(self) -> str:
        if not self._exponents:
            return "Dimension(dimensionless)"
        parts = []
        for dim in _DIMENSION_SYMBOLS:
            exp = self._exponents.get(dim, 0)
            if exp == 0:
                continue
            parts.append(dim if exp == 1 else f"{dim}^{exp}")
        return "Dimension(" + " * ".join(parts) + ")"

    def __str__(self) -> str:
        if not self._exponents:
            return "dimensionless"
        parts = []
        for dim in _DIMENSION_SYMBOLS:
            exp = self._exponents.get(dim, 0)
            if exp == 0:
                continue
            parts.append(dim if exp == 1 else f"{dim}^{exp}")
        return " * ".join(parts)


def _ensure_finite_number(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _validation(f"{where} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise _validation(f"{where} is too large for f64") from exc
    if not math.isfinite(result):
        raise _validation(f"{where} must be finite")
    return result


@dataclass(frozen=True)
class Unit:
    """A named unit with a dimension and an exact-to-model SI scale factor.

    ``scale_to_si`` is the multiplicative factor such that
    ``value_in_unit * scale_to_si`` is the value in SI base units for the
    dimension.
    """

    symbol: str
    dimension: Dimension
    scale_to_si: float

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, str) or not self.symbol:
            raise _validation("unit symbol must be a non-empty string")
        if not isinstance(self.dimension, Dimension):
            raise _validation("unit dimension must be a Dimension")
        scale = _ensure_finite_number(self.scale_to_si, "unit scale_to_si")
        if scale <= 0.0:
            raise _validation("unit scale_to_si must be positive")
        object.__setattr__(self, "scale_to_si", scale)

    def convert(self, value: float, target: "Unit") -> float:
        """Convert a numeric value from this unit to ``target``."""
        if not isinstance(target, Unit):
            raise _validation("conversion target must be a Unit")
        if self.dimension != target.dimension:
            raise _validation(
                f"cannot convert between {self.dimension} and {target.dimension}"
            )
        magnitude = _ensure_finite_number(value, "value")
        return _to_float(Fraction(magnitude) * Fraction(self.scale_to_si)
                         / Fraction(target.scale_to_si), "converted value")

    def quantity(self, value: float) -> "Quantity":
        return Quantity(value, self)

    def __repr__(self) -> str:
        return f"Unit({self.symbol!r})"

    def __str__(self) -> str:
        return self.symbol


class Quantity(_Immutable):
    """A numeric value with a unit."""

    __slots__ = ("value", "unit")

    def __init__(self, value: float, unit: Unit) -> None:
        if not isinstance(unit, Unit):
            raise _validation("quantity unit must be a Unit")
        object.__setattr__(self, "value", _ensure_finite_number(value, "quantity value"))
        object.__setattr__(self, "unit", unit)

    def __reduce__(self):
        return (Quantity, (self.value, self.unit))

    @property
    def dimension(self) -> Dimension:
        return self.unit.dimension

    def to(self, target: Unit) -> "Quantity":
        return Quantity(self.unit.convert(self.value, target), target)

    def _coerce_compatible(self, other: "Quantity") -> "Quantity":
        if not isinstance(other, Quantity):
            raise _validation("operation requires a Quantity")
        if self.dimension != other.dimension:
            raise _validation(
                f"dimension mismatch: {self.dimension} vs {other.dimension}"
            )
        return other.to(self.unit)

    def __add__(self, other: Any) -> "Quantity":
        if not isinstance(other, Quantity):
            return NotImplemented
        rhs = self._coerce_compatible(other)
        return Quantity(self.value + rhs.value, self.unit)

    def __sub__(self, other: Any) -> "Quantity":
        if not isinstance(other, Quantity):
            return NotImplemented
        rhs = self._coerce_compatible(other)
        return Quantity(self.value - rhs.value, self.unit)

    def __mul__(self, other: Any) -> "Quantity":
        if isinstance(other, Quantity):
            new_unit = Unit(
                f"{self.unit.symbol}*{other.unit.symbol}",
                self.unit.dimension * other.unit.dimension,
                self.unit.scale_to_si * other.unit.scale_to_si,
            )
            return Quantity(_to_float(Fraction(self.value) * Fraction(other.value), "product"),
                            new_unit)
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        scalar = _ensure_finite_number(other, "scalar")
        return Quantity(_to_float(Fraction(self.value) * Fraction(scalar), "product"), self.unit)

    def __rmul__(self, other: Any) -> "Quantity":
        return self.__mul__(other)

    def __truediv__(self, other: Any) -> "Quantity":
        if isinstance(other, Quantity):
            if other.value == 0.0:
                raise _execution("division by zero")
            new_unit = Unit(
                f"{self.unit.symbol}/{other.unit.symbol}",
                self.unit.dimension / other.unit.dimension,
                self.unit.scale_to_si / other.unit.scale_to_si,
            )
            return Quantity(_to_float(Fraction(self.value) / Fraction(other.value), "quotient"),
                            new_unit)
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        scalar = _ensure_finite_number(other, "scalar")
        if scalar == 0.0:
            raise _execution("division by zero")
        return Quantity(_to_float(Fraction(self.value) / Fraction(scalar), "quotient"), self.unit)

    def __repr__(self) -> str:
        return f"Quantity({self.value!r}, {self.unit!r})"

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Quantity):
            return NotImplemented
        if self.dimension != other.dimension:
            return False
        # Exact SI values cannot overflow; allow only the rounding of the stored floats.
        left = Fraction(self.value) * Fraction(self.unit.scale_to_si)
        right = Fraction(other.value) * Fraction(other.unit.scale_to_si)
        return abs(left - right) <= Fraction(4, 2 ** 52) * max(abs(left), abs(right))


class Measurement(_Immutable):
    """A measured value with absolute uncertainty and a unit.

    ``uncertainty`` is absolute standard uncertainty (sigma) in the same unit as
    ``value``. Propagation uses standard first-order independent-error formulas.
    """

    __slots__ = ("value", "uncertainty", "unit")

    def __init__(self, value: float, uncertainty: float, unit: Unit) -> None:
        if not isinstance(unit, Unit):
            raise _validation("measurement unit must be a Unit")
        object.__setattr__(self, "value", _ensure_finite_number(value, "measurement value"))
        sigma = _ensure_finite_number(uncertainty, "measurement uncertainty")
        if sigma < 0.0:
            raise _validation("measurement uncertainty must be non-negative")
        object.__setattr__(self, "unit", unit)
        object.__setattr__(self, "uncertainty", sigma)

    def __reduce__(self):
        return (Measurement, (self.value, self.uncertainty, self.unit))

    @property
    def dimension(self) -> Dimension:
        return self.unit.dimension

    @property
    def relative_uncertainty(self) -> float:
        if self.value == 0.0:
            if self.uncertainty == 0.0:
                return 0.0
            raise _validation("relative uncertainty undefined for value 0 with nonzero uncertainty")
        return abs(_to_float(Fraction(self.uncertainty) / Fraction(self.value),
                             "relative uncertainty"))

    def to(self, target: Unit) -> "Measurement":
        if not isinstance(target, Unit):
            raise _validation("conversion target must be a Unit")
        if self.dimension != target.dimension:
            raise _validation(f"cannot convert between {self.dimension} and {target.dimension}")
        factor = Fraction(self.unit.scale_to_si) / Fraction(target.scale_to_si)
        return Measurement(_to_float(Fraction(self.value) * factor, "converted value"),
                           _to_float(Fraction(self.uncertainty) * factor, "converted uncertainty"),
                           target)

    def _coerce_compatible(self, other: "Measurement") -> "Measurement":
        if not isinstance(other, Measurement):
            raise _validation("operation requires a Measurement")
        if self.dimension != other.dimension:
            raise _validation(f"dimension mismatch: {self.dimension} vs {other.dimension}")
        return other.to(self.unit)

    def __add__(self, other: Any) -> "Measurement":
        if not isinstance(other, Measurement):
            return NotImplemented
        rhs = self._coerce_compatible(other)
        return Measurement(
            self.value + rhs.value,
            math.hypot(self.uncertainty, rhs.uncertainty),
            self.unit,
        )

    def __sub__(self, other: Any) -> "Measurement":
        if not isinstance(other, Measurement):
            return NotImplemented
        rhs = self._coerce_compatible(other)
        return Measurement(
            self.value - rhs.value,
            math.hypot(self.uncertainty, rhs.uncertainty),
            self.unit,
        )

    def __mul__(self, other: Any) -> "Measurement":
        if isinstance(other, Measurement):
            value = _to_float(Fraction(self.value) * Fraction(other.value), "product")
            # first-order independent propagation
            sigma = _sigma(Fraction(other.value) * Fraction(self.uncertainty),
                           Fraction(self.value) * Fraction(other.uncertainty))
            new_unit = Unit(
                f"{self.unit.symbol}*{other.unit.symbol}",
                self.unit.dimension * other.unit.dimension,
                self.unit.scale_to_si * other.unit.scale_to_si,
            )
            return Measurement(value, sigma, new_unit)
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        scalar = _ensure_finite_number(other, "scalar")
        return Measurement(_to_float(Fraction(self.value) * Fraction(scalar), "product"),
                           abs(_to_float(Fraction(self.uncertainty) * Fraction(scalar), "product")),
                           self.unit)

    def __rmul__(self, other: Any) -> "Measurement":
        return self.__mul__(other)

    def __truediv__(self, other: Any) -> "Measurement":
        if isinstance(other, Measurement):
            if other.value == 0.0:
                raise _execution("division by zero")
            value = _to_float(Fraction(self.value) / Fraction(other.value), "quotient")
            sigma = _sigma(Fraction(self.uncertainty) / Fraction(other.value),
                           Fraction(self.value) * Fraction(other.uncertainty)
                           / Fraction(other.value) ** 2)
            new_unit = Unit(
                f"{self.unit.symbol}/{other.unit.symbol}",
                self.unit.dimension / other.unit.dimension,
                self.unit.scale_to_si / other.unit.scale_to_si,
            )
            return Measurement(value, sigma, new_unit)
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        scalar = _ensure_finite_number(other, "scalar")
        if scalar == 0.0:
            raise _execution("division by zero")
        return Measurement(_to_float(Fraction(self.value) / Fraction(scalar), "quotient"),
                           abs(_to_float(Fraction(self.uncertainty) / Fraction(scalar), "quotient")),
                           self.unit)

    def __repr__(self) -> str:
        return f"Measurement({self.value!r}, {self.uncertainty!r}, {self.unit!r})"


# Backward-compatible alias used by earlier draft tests/name in this worktree.
Uncertainty = Measurement


# Predefined SI and common derived units.
m = Unit("m", Dimension({"length": 1}), 1.0)
s = Unit("s", Dimension({"time": 1}), 1.0)
kg = Unit("kg", Dimension({"mass": 1}), 1.0)
K = Unit("K", Dimension({"temperature": 1}), 1.0)
A = Unit("A", Dimension({"current": 1}), 1.0)
mol = Unit("mol", Dimension({"amount": 1}), 1.0)
cd = Unit("cd", Dimension({"luminous_intensity": 1}), 1.0)

km = Unit("km", Dimension({"length": 1}), 1000.0)
cm = Unit("cm", Dimension({"length": 1}), 0.01)
mm = Unit("mm", Dimension({"length": 1}), 0.001)
ms = Unit("ms", Dimension({"time": 1}), 0.001)
minute = Unit("min", Dimension({"time": 1}), 60.0)
hour = Unit("h", Dimension({"time": 1}), 3600.0)
g = Unit("g", Dimension({"mass": 1}), 0.001)

Hz = Unit("Hz", Dimension({"time": -1}), 1.0)
N = Unit("N", Dimension({"mass": 1, "length": 1, "time": -2}), 1.0)
Pa = Unit("Pa", Dimension({"mass": 1, "length": -1, "time": -2}), 1.0)
J = Unit("J", Dimension({"mass": 1, "length": 2, "time": -2}), 1.0)
W = Unit("W", Dimension({"mass": 1, "length": 2, "time": -3}), 1.0)

mi = Unit("mi", Dimension({"length": 1}), 1609.344)
yd = Unit("yd", Dimension({"length": 1}), 0.9144)
ft = Unit("ft", Dimension({"length": 1}), 0.3048)
inch = Unit("in", Dimension({"length": 1}), 0.0254)
in_ = inch
lb = Unit("lb", Dimension({"mass": 1}), 0.45359237)


def _require_same_dimension(left: Quantity | Measurement, right: Quantity | Measurement) -> None:
    if left.dimension != right.dimension:
        raise _validation(f"dimension mismatch: {left.dimension} vs {right.dimension}")


# Library-layer operation metadata/evaluator. This is intentionally NOT wired
# into core graph dispatch; ADR-0016 keeps units/uncertainty as a library layer.
UNIT_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {}
UNC_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {}
for _name in ("add", "sub", "mul", "div"):
    UNIT_OPS[f"core.unit.{_name}"] = (("left", "right"), ("quantity", "quantity"), "quantity")
    UNIT_OPS[f"core.unit.{_name}.checked"] = (("left", "right"), ("quantity", "quantity"), "quantity")
    UNC_OPS[f"core.uncertainty.{_name}"] = (("left", "right"), ("measurement", "measurement"), "measurement")


def evaluate(op: str, args: list[Any] | tuple[Any, ...], where: str = "units") -> Any:
    """Evaluate a library-layer unit/uncertainty operation.

    This helper exists for library use/tests and is fail-closed. It is not a
    Core graph dispatch entry point.
    """
    if not isinstance(op, str):
        raise _validation(f"{where}: operation name must be a string")
    if not isinstance(args, (list, tuple)) or len(args) != 2:
        raise _validation(f"{where}: expected exactly 2 arguments")
    left, right = args

    if op.startswith("core.unit."):
        if not isinstance(left, Quantity) or not isinstance(right, Quantity):
            raise _validation(f"{where}: unit operations require Quantity values")
        if op in ("core.unit.add", "core.unit.add.checked"):
            _require_same_dimension(left, right)
            return left + right
        if op in ("core.unit.sub", "core.unit.sub.checked"):
            _require_same_dimension(left, right)
            return left - right
        if op in ("core.unit.mul", "core.unit.mul.checked"):
            return left * right
        if op in ("core.unit.div", "core.unit.div.checked"):
            return left / right
        raise NovaError(
            f"{where}: unsupported unit operation {op}",
            code=ErrorCode.UNSUPPORTED_OPERATION,
            category=ErrorCategory.UNSUPPORTED,
        )

    if op.startswith("core.uncertainty."):
        if not isinstance(left, Measurement) or not isinstance(right, Measurement):
            raise _validation(f"{where}: uncertainty operations require Measurement values")
        if op == "core.uncertainty.add":
            _require_same_dimension(left, right)
            return left + right
        if op == "core.uncertainty.sub":
            _require_same_dimension(left, right)
            return left - right
        if op == "core.uncertainty.mul":
            return left * right
        if op == "core.uncertainty.div":
            return left / right
        raise NovaError(
            f"{where}: unsupported uncertainty operation {op}",
            code=ErrorCode.UNSUPPORTED_OPERATION,
            category=ErrorCategory.UNSUPPORTED,
        )

    raise NovaError(
        f"{where}: unknown operation {op}",
        code=ErrorCode.UNSUPPORTED_OPERATION,
        category=ErrorCategory.UNSUPPORTED,
    )


__all__ = [
    "A",
    "Dimension",
    "Hz",
    "J",
    "K",
    "Measurement",
    "N",
    "Pa",
    "Quantity",
    "Uncertainty",
    "Unit",
    "W",
    "cd",
    "cm",
    "evaluate",
    "ft",
    "g",
    "hour",
    "in_",
    "inch",
    "kg",
    "km",
    "lb",
    "m",
    "mi",
    "minute",
    "mm",
    "mol",
    "ms",
    "s",
    "yd",
    "UNIT_OPS",
    "UNC_OPS",
]
