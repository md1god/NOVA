"""Deterministic bytes values and operations for NOVA Core.

``bytes`` is an immutable sequence of unsigned byte values (0..255).
No implicit encoding/decoding and no host-dependent behavior.
"""
from __future__ import annotations

from typing import Any, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

BYTES_TYPE = "bytes"
MAX_BYTE = 255

# op -> (input names, input types, output type)
BYTES_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "core.bytes.eq": (("left", "right"), ("bytes", "bytes"), "bool"),
    "core.bytes.len": (("value",), ("bytes",), "i32"),
    "core.bytes.get": (("value", "index"), ("bytes", "i32"), "i32"),
    "core.bytes.slice": (("value", "start", "end"), ("bytes", "i32", "i32"), "bytes"),
    "core.bytes.concat": (("left", "right"), ("bytes", "bytes"), "bytes"),
    "core.bytes.from_str": (("value",), ("str",), "bytes"),
}


def _fail(message: str, *, code: str = ErrorCode.VALIDATION_ERROR,
          category: str = ErrorCategory.VALIDATION, payload: dict[str, Any] | None = None) -> None:
    raise NovaError(message, code=code, category=category, payload=payload)


def to_bytes(value: Any, where: str, max_length: int) -> tuple[int, ...]:
    """Validate and normalize a bytes constant/input to an immutable tuple of ints 0..255."""
    if not isinstance(value, (list, tuple)):
        _fail(f"{where}: expected a bytes value (array of integers 0..255).")
    if len(value) > max_length:
        _fail(
            f"{where}: bytes length {len(value)} exceeds the limit of {max_length}.",
            code=ErrorCode.CELL_BUDGET_EXCEEDED,
            category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_length, "kind": "bytes_length"},
        )
    out: list[int] = []
    for i, item in enumerate(value):
        if type(item) is not int or not (0 <= item <= MAX_BYTE):
            _fail(f"{where}[{i}]: expected an integer byte value in range [0, 255].")
        out.append(item)
    return tuple(out)


def normalize(value: Any, value_type: str, where: str, max_length: int) -> Any:
    if value_type == BYTES_TYPE:
        return to_bytes(value, where, max_length)
    return value


def export(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    return value


def _check_index(index: Any, length: int, where: str) -> int:
    if type(index) is not int:
        _fail(f"{where}: index must be i32.")
    if index < 0 or index >= length:
        _fail(
            f"{where}: index {index} out of range for bytes of length {length}.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "index": index, "length": length},
        )
    return index


def _check_slice_bounds(start: Any, end: Any, length: int, where: str) -> tuple[int, int]:
    if type(start) is not int or type(end) is not int:
        _fail(f"{where}: slice bounds must be i32.")
    if start < 0 or end < start or end > length:
        _fail(
            f"{where}: slice bounds [{start}, {end}) are invalid for bytes of length {length}.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "start": start, "end": end, "length": length},
        )
    return start, end


def evaluate(op: str, args: Sequence[Any], where: str, max_length: int) -> Any:
    if op == "core.bytes.eq":
        left, right = args
        return left == right
    if op == "core.bytes.len":
        (value,) = args
        # Length fits i32 because max_length is bounded well below i32 max.
        if len(value) > 2**31 - 1:
            _fail(f"{where}: bytes length does not fit in i32.", code=ErrorCode.OVERFLOW,
                  category=ErrorCategory.EXECUTION, payload={"where": where, "op": op})
        return len(value)
    if op == "core.bytes.get":
        value, index = args
        _check_index(index, len(value), where)
        return value[index]
    if op == "core.bytes.slice":
        value, start, end = args
        start, end = _check_slice_bounds(start, end, len(value), where)
        return value[start:end]
    if op == "core.bytes.concat":
        left, right = args
        total = len(left) + len(right)
        if total > max_length:
            _fail(
                f"{where}: bytes length {total} exceeds the limit of {max_length}.",
                code=ErrorCode.CELL_BUDGET_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"where": where, "limit": max_length, "kind": "bytes_length"},
            )
        return left + right
    if op == "core.bytes.from_str":
        (value,) = args
        if not isinstance(value, str):
            _fail(f"{where}: expected a Unicode string value.")
        try:
            encoded = value.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            _fail(f"{where}: string cannot be encoded as UTF-8.")
        if len(encoded) > max_length:
            _fail(
                f"{where}: bytes length {len(encoded)} exceeds the limit of {max_length}.",
                code=ErrorCode.CELL_BUDGET_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"where": where, "limit": max_length, "kind": "bytes_length"},
            )
        return tuple(encoded)
    _fail(
        f"Unsupported operation {op!r}.",
        code=ErrorCode.UNSUPPORTED_OPERATION,
        category=ErrorCategory.UNSUPPORTED,
        payload={"where": where, "op": op},
    )
