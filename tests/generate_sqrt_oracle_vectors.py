"""Emit deterministic binary64 sqrt vectors from the high-precision Decimal oracle."""
import json

from test_sqrt_oracle import _bits, _curated_values, _decimal_sqrt_oracle, _seeded_values


values = _curated_values() + _seeded_values()
vectors = [
    {
        "input_bits": _bits(value).hex(),
        "sqrt_bits": _bits(_decimal_sqrt_oracle(value)).hex(),
    }
    for value in values
]
print(json.dumps({
    "format": "nova.f64.sqrt-oracle/1",
    "precision_decimal_digits": 800,
    "vectors": vectors,
}, separators=(",", ":")))
