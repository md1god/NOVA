"""Unsigned 64-bit integer operations (checked arithmetic, comparisons, explicit casts).

``core.i64.to_u64.checked`` and ``core.u64.to_i64.checked`` convert between signed/unsigned 64-bit
values (an error when the value is out of range). Division truncates toward zero and every checked
operation that leaves the u64 range is an error. Both Python executors share this implementation;
the browser verifier has a separate BigInt implementation.
"""
from __future__ import annotations

from typing import Any, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

U64_MIN, U64_MAX = 0, 2**64 - 1
I64_MIN, I64_MAX = -(2**63), 2**63 - 1

_ARITH = ("add", "sub", "mul", "div", "rem")
_COMPARE = {"eq": lambda a, b: a == b, "ne": lambda a, b: a != b, "lt": lambda a, b: a < b,
            "le": lambda a, b: a <= b, "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b}

U64_OPS: dict[str, tuple] = {}
for _name in _ARITH:
    U64_OPS[f"core.u64.{_name}.checked"] = (("left", "right"), ("u64", "u64"), "u64")
for _name in _COMPARE:
    U64_OPS[f"core.u64.{_name}"] = (("left", "right"), ("u64", "u64"), "bool")
U64_OPS["core.i64.to_u64.checked"] = (("value",), ("i64",), "u64")
U64_OPS["core.u64.to_i64.checked"] = (("value",), ("u64",), "i64")


def evaluate(op: str, args: Sequence[Any], where: str) -> Any:
    if op == "core.i64.to_u64.checked":
        if not 0 <= args[0] <= U64_MAX:
            raise NovaError(
                f"{where}: value does not fit in u64.",
                code=ErrorCode.OVERFLOW,
                category=ErrorCategory.EXECUTION,
                payload={"where": where, "op": op, "from_type": "i64", "to_type": "u64", "value": args[0]},
            )
        return args[0]
    if op == "core.u64.to_i64.checked":
        if not I64_MIN <= args[0] <= I64_MAX:
            raise NovaError(
                f"{where}: value does not fit in i64.",
                code=ErrorCode.OVERFLOW,
                category=ErrorCategory.EXECUTION,
                payload={"where": where, "op": op, "from_type": "u64", "to_type": "i64", "value": args[0]},
            )
        return args[0]
    kind = op.rsplit(".", 2)[1] if op.endswith(".checked") else op.rsplit(".", 1)[1]
    if kind in _COMPARE:
        return _COMPARE[kind](args[0], args[1])
    a, b = args
    if kind in ("div", "rem"):
        if b == 0:
            raise NovaError(
                f"{where}: division by zero.",
                code=ErrorCode.DIVIDE_BY_ZERO,
                category=ErrorCategory.EXECUTION,
                payload={"where": where, "op": op},
            )
        q = a // b
        result = q if kind == "div" else a - q * b
    else:
        result = a + b if kind == "add" else a - b if kind == "sub" else a * b
    if not U64_MIN <= result <= U64_MAX:
        raise NovaError(
            f"{where}: checked arithmetic overflow.",
            code=ErrorCode.OVERFLOW,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "op": op},
        )
    return result
