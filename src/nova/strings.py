"""Deterministic bounded string operations for NOVA Core.

Strings are immutable sequences of Unicode scalar values (code points). Every
new operation is pure and bounded by the module-wide ``max_array_length`` limit
for produced strings/bytes. Indices and bounds are explicit half-open ranges and
fail closed; no implicit str/bytes/numeric coercion is performed.
"""
from __future__ import annotations

from typing import Any, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

STR_TYPE = "str"

# op -> (input names, input types, output type)
STR_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "core.str.len": (("value",), ("str",), "i32"),
    "core.str.concat": (("left", "right"), ("str", "str"), "str"),
    "core.str.get": (("value", "index"), ("str", "i32"), "i32"),
    "core.str.slice": (("value", "start", "end"), ("str", "i32", "i32"), "str"),
    "core.str.from_i32": (("value",), ("i32",), "str"),
    "core.str.parse_i32": (("value",), ("str",), "i32"),
    "core.str.from_bytes": (("value",), ("bytes",), "str"),
}

I32_MIN = -(2**31)
I32_MAX = 2**31 - 1


def _fail(message: str, *, code: str = ErrorCode.VALIDATION_ERROR,
          category: str = ErrorCategory.VALIDATION, payload: dict[str, Any] | None = None) -> None:
    raise NovaError(message, code=code, category=category, payload=payload)


def _check_str(value: Any, where: str) -> str:
    if not isinstance(value, str):
        _fail(f"{where}: expected a Unicode string value.")
    return value


def _check_length(length: int, max_length: int, where: str, kind: str) -> None:
    if length > max_length:
        _fail(
            f"{where}: {kind} length {length} exceeds the limit of {max_length}.",
            code=ErrorCode.CELL_BUDGET_EXCEEDED,
            category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_length, "kind": kind},
        )


def _check_index(index: Any, length: int, where: str) -> int:
    if type(index) is not int:
        _fail(f"{where}: index must be i32.")
    if index < 0 or index >= length:
        _fail(
            f"{where}: index {index} out of range for string of length {length}.",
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
            f"{where}: slice bounds [{start}, {end}) are invalid for string of length {length}.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "start": start, "end": end, "length": length},
        )
    return start, end


def evaluate(op: str, args: Sequence[Any], where: str, max_length: int) -> Any:
    if op == "core.str.len":
        (value,) = args
        value = _check_str(value, where)
        if len(value) > I32_MAX:
            _fail(f"{where}: string length does not fit in i32.", code=ErrorCode.OVERFLOW,
                  category=ErrorCategory.EXECUTION, payload={"where": where, "op": op})
        return len(value)
    if op == "core.str.concat":
        left, right = args
        left = _check_str(left, where)
        right = _check_str(right, where)
        total = len(left) + len(right)
        _check_length(total, max_length, where, "str_length")
        return left + right
    if op == "core.str.get":
        value, index = args
        value = _check_str(value, where)
        _check_index(index, len(value), where)
        return ord(value[index])
    if op == "core.str.slice":
        value, start, end = args
        value = _check_str(value, where)
        start, end = _check_slice_bounds(start, end, len(value), where)
        out = value[start:end]
        _check_length(len(out), max_length, where, "str_length")
        return out
    if op == "core.str.from_i32":
        (value,) = args
        if type(value) is not int or not I32_MIN <= value <= I32_MAX:
            _fail(f"{where}: value must be an i32.")
        return str(value)
    if op == "core.str.parse_i32":
        (value,) = args
        value = _check_str(value, where)
        if not value or len(value) > 12:
            _fail(f"{where}: invalid i32 literal.")
        digits = value[1:] if value[0] == "-" else value
        if not digits.isascii() or not digits.isdigit():
            _fail(f"{where}: invalid i32 literal.")
        if len(digits) > 1 and digits[0] == "0":
            _fail(f"{where}: invalid i32 literal.")
        if value == "-0":
            _fail(f"{where}: invalid i32 literal.")
        parsed = int(value)
        if not I32_MIN <= parsed <= I32_MAX:
            _fail(f"{where}: i32 literal out of range.", code=ErrorCode.OVERFLOW,
                  category=ErrorCategory.EXECUTION, payload={"where": where, "op": op})
        return parsed
    if op == "core.str.from_bytes":
        (value,) = args
        if not isinstance(value, (list, tuple)):
            _fail(f"{where}: expected a bytes value.")
        try:
            encoded = bytes(value)
            decoded = encoded.decode("utf-8", errors="strict")
        except (ValueError, UnicodeDecodeError):
            _fail(f"{where}: bytes are not valid UTF-8.")
        _check_length(len(decoded), max_length, where, "str_length")
        return decoded
    _fail(
        f"Unsupported operation {op!r}.",
        code=ErrorCode.UNSUPPORTED_OPERATION,
        category=ErrorCategory.UNSUPPORTED,
        payload={"where": where, "op": op},
    )
