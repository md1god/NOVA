"""Emit deterministic binary64 arithmetic/comparison vectors from the rational oracle."""
import json

from test_f64_oracle import (
    BINARY_OPS,
    COMPARE_OPS,
    _all_pairs,
    _bits_hex,
    _oracle_binary,
    _oracle_comparison,
    _oracle_unary,
)


def _vector(left, right):
    results = {}
    for op in BINARY_OPS:
        try:
            results[op] = _bits_hex(_oracle_binary(op, left, right))
        except (OverflowError, ZeroDivisionError):
            results[op] = None
    return {
        "left_bits": _bits_hex(left),
        "right_bits": _bits_hex(right),
        "results": results,
        "comparisons": {op: _oracle_comparison(op, left, right) for op in COMPARE_OPS},
        "unary": {
            "neg": _bits_hex(_oracle_unary("neg", left)),
            "abs": _bits_hex(_oracle_unary("abs", left)),
        },
    }


vectors = [_vector(left, right) for left, right in _all_pairs()]
print(json.dumps({
    "format": "nova.f64.arithmetic-oracle/1",
    "oracle": "exact rational with correctly rounded binary64 conversion",
    "count": len(vectors),
    "vectors": vectors,
}, separators=(",", ":")))
