"""Restricted, decidable refinement-value primitives for NOVA.

This module deliberately supports only inclusive integer intervals over u8/i32/i64/u64.
It never evaluates user-provided expressions or callbacks. The API is an implementation
slice for checked construction; integration into Core module declarations and graph
constant/input validation remains a separate, explicitly incomplete step.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError

_BASE_RANGES = {
    "u8": (0, 2**8 - 1),
    "i32": (-(2**31), 2**31 - 1),
    "i64": (-(2**63), 2**63 - 1),
    "u64": (0, 2**64 - 1),
}
_NAME = re.compile(r"[A-Z][A-Za-z0-9_]{0,63}\Z")


@dataclass(frozen=True)
class RefinementType:
    """A named integer subtype with inclusive lower and upper bounds."""
    name: str
    base_type: str
    minimum: int
    maximum: int

    def __post_init__(self) -> None:
        if type(self.name) is not str or not _NAME.fullmatch(self.name):
            raise ValueError("refinement name must start with an uppercase ASCII letter")
        if type(self.base_type) is not str or self.base_type not in _BASE_RANGES:
            raise ValueError("refinement base_type must be u8, i32, i64 or u64")
        if type(self.minimum) is not int or type(self.maximum) is not int:
            raise ValueError("refinement bounds must be integer literals, not bool/float")
        low, high = _BASE_RANGES[self.base_type]
        if not low <= self.minimum <= self.maximum <= high:
            raise ValueError(f"refinement bounds must fit the {self.base_type} range [{low}, {high}]")


@dataclass(frozen=True)
class RefinedValue:
    """A value that satisfies one named refinement, even when constructed directly."""
    refinement: RefinementType
    value: int

    def __post_init__(self) -> None:
        if not isinstance(self.refinement, RefinementType):
            raise TypeError("refined value requires a RefinementType")
        if type(self.value) is not int:
            raise ValueError("refined value must be a plain integer, not bool or another type")
        low, high = _BASE_RANGES[self.refinement.base_type]
        if not (
            low <= self.value <= high
            and self.refinement.minimum <= self.value <= self.refinement.maximum
        ):
            raise ValueError(
                f"value is outside refinement {self.refinement.name} "
                f"({self.refinement.base_type} in "
                f"[{self.refinement.minimum}, {self.refinement.maximum}])"
            )


@dataclass(frozen=True)
class RefinementResult:
    """Non-throwing checked-construction result."""
    value: RefinedValue | None = None
    error: NovaError | None = None

    def __post_init__(self) -> None:
        if (self.value is None) == (self.error is None):
            raise ValueError("refinement result must contain exactly one of value or error")
        if self.value is not None and not isinstance(self.value, RefinedValue):
            raise TypeError("refinement result value must be a RefinedValue")
        if self.error is not None and not isinstance(self.error, NovaError):
            raise TypeError("refinement result error must be a NovaError")

    @property
    def ok(self) -> bool:
        return self.error is None

    def unwrap(self) -> RefinedValue:
        if self.error is not None:
            raise self.error
        if self.value is None:  # defensive invariant check
            raise RuntimeError("invalid refinement result: neither value nor error")
        return self.value


def check_value(refinement: RefinementType, value: Any, *, where: str = "refinement input") -> RefinedValue:
    """Validate one integer value and return an immutable typed wrapper."""
    if not isinstance(refinement, RefinementType):
        raise TypeError("refinement must be a RefinementType")
    if type(where) is not str or len(where) > 256:
        raise ValueError("where must be a string of at most 256 characters")
    valid_base = type(value) is int
    low, high = _BASE_RANGES[refinement.base_type]
    in_base = valid_base and low <= value <= high
    in_refinement = in_base and refinement.minimum <= value <= refinement.maximum
    if not in_refinement:
        received_type = type(value).__name__
        raise NovaError(
            f"{where}: received {received_type} outside refinement {refinement.name} "
            f"({refinement.base_type} in [{refinement.minimum}, {refinement.maximum}]).",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={
                "where": where,
                "type": refinement.name,
                "base_type": refinement.base_type,
                "minimum": refinement.minimum,
                "maximum": refinement.maximum,
            },
        )
    return RefinedValue(refinement, value)


def try_construct(refinement: RefinementType, value: Any, *, where: str = "refinement constructor") -> RefinementResult:
    """Construct a refined value without raising for a failed predicate check."""
    try:
        return RefinementResult(value=check_value(refinement, value, where=where))
    except NovaError as error:
        return RefinementResult(error=error)


class RefinementRegistry:
    """Small deterministic registry; duplicate names are rejected, never overwritten."""

    def __init__(self, refinements: tuple[RefinementType, ...] | list[RefinementType] = ()):
        self._types: dict[str, RefinementType] = {}
        for refinement in refinements:
            self.register(refinement)

    def register(self, refinement: RefinementType) -> None:
        if not isinstance(refinement, RefinementType):
            raise TypeError("registry entries must be RefinementType values")
        if refinement.name in self._types:
            raise ValueError(f"duplicate refinement type {refinement.name!r}")
        self._types[refinement.name] = refinement

    def get(self, name: str) -> RefinementType:
        if type(name) is not str:
            raise TypeError("refinement name must be a string")
        try:
            return self._types[name]
        except KeyError:
            raise KeyError(f"unknown refinement type {name!r}") from None

    def construct(self, name: str, value: Any, *, where: str = "refinement constructor") -> RefinementResult:
        return try_construct(self.get(name), value, where=where)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._types))
