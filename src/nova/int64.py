"""Signed 64-bit integer operations (checked arithmetic, comparisons, explicit casts).

There is no implicit conversion: ``core.i32.to_i64`` widens (always exact) and
``core.i64.to_i32.checked`` narrows (an error if the value does not fit). Division truncates toward zero
and every checked operation that leaves the i64 range is an error, as for i32. Both Python executors share
this implementation, so i64 is not yet independently implemented in Python. The browser verifier has a
separate BigInt implementation with differential tests for arithmetic, overflow, comparisons, and casts.
"""
from __future__ import annotations

from typing import Any, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

I64_MIN, I64_MAX = -(2**63), 2**63 - 1
I32_MIN, I32_MAX = -(2**31), 2**31 - 1

_ARITH = ("add", "sub", "mul", "div", "rem")
_COMPARE = {"eq": lambda a, b: a == b, "ne": lambda a, b: a != b, "lt": lambda a, b: a < b,
            "le": lambda a, b: a <= b, "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b}

I64_OPS: dict[str, tuple] = {}
for _name in _ARITH:
    I64_OPS[f"core.i64.{_name}.checked"] = (("left", "right"), ("i64", "i64"), "i64")
for _name in _COMPARE:
    I64_OPS[f"core.i64.{_name}"] = (("left", "right"), ("i64", "i64"), "bool")
I64_OPS["core.i32.to_i64"] = (("value",), ("i32",), "i64")
I64_OPS["core.i64.to_i32.checked"] = (("value",), ("i64",), "i32")


def evaluate(op: str, args: Sequence[Any], where: str) -> Any:
    if op == "core.i32.to_i64":
        return args[0]
    if op == "core.i64.to_i32.checked":
        if not I32_MIN <= args[0] <= I32_MAX:
            raise NovaError(
                f"{where}: value does not fit in i32.",
                code=ErrorCode.OVERFLOW,
                category=ErrorCategory.EXECUTION,
                payload={"where": where, "op": op, "from_type": "i64", "to_type": "i32", "value": args[0]},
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
        q = abs(a) // abs(b)
        q = -q if (a < 0) != (b < 0) else q
        result = q if kind == "div" else a - q * b
    else:
        result = a + b if kind == "add" else a - b if kind == "sub" else a * b
    if not I64_MIN <= result <= I64_MAX:
        raise NovaError(
            f"{where}: checked arithmetic overflow.",
            code=ErrorCode.OVERFLOW,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "op": op},
        )
    return result
