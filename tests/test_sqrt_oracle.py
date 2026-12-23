"""Independent high-precision oracle checks for NOVA's binary64 square root.

The Decimal implementation is deliberately separate from the platform libm sqrt used
by the reference numeric primitive. This is a regression oracle, not a proof of
cross-architecture reproducibility.
"""
import math
import random
import struct
import unittest
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

from nova.core import execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


def _bits(value):
    return struct.pack(">d", value)


def _decimal_sqrt_oracle(value):
    # 800 decimal digits leave a very large guard precision before binary64 rounding.
    # Decimal.sqrt is correctly rounded in the active Decimal context.
    with localcontext() as context:
        context.prec = 800
        context.rounding = ROUND_HALF_EVEN
        return float(Decimal.from_float(value).sqrt())


def _execute(value, backend):
    module = parse_text(
        "module sqrt_oracle\n"
        "graph main {\n"
        "  input x: f64\n"
        "  y: f64 = core.f64.sqrt(value: x)\n"
        "  out y = y\n"
        "}\n"
    )
    return backend(module, None, None, {"x": value})["y"]


def _curated_values():
    values = [
        -0.0,
        0.0,
        math.ulp(0.0),
        math.nextafter(math.ulp(0.0), 1.0),
        float.fromhex("0x1.0000000000000p-1022"),
        float.fromhex("0x1.fffffffffffffp-1022"),
        0.5,
        math.nextafter(1.0, 0.0),
        1.0,
        math.nextafter(1.0, math.inf),
        2.0,
        float.fromhex("0x1.fffffffffffffp+1023"),
    ]
    if len(values) != len({_bits(value) for value in values}):
        raise AssertionError("Curated binary64 oracle inputs must be unique.")
    return values


def _seeded_values():
    rng = random.Random(0x4E4F5641)
    values = []
    while len(values) < 128:
        raw = rng.getrandbits(63)  # sign bit clear
        value = struct.unpack(">d", raw.to_bytes(8, "big"))[0]
        if math.isfinite(value):
            values.append(value)
    return values


class SqrtOracle(unittest.TestCase):
    def test_curated_binary64_boundaries_match_decimal_oracle(self):
        for value in _curated_values():
            expected = _decimal_sqrt_oracle(value)
            for backend in (execute_module, execute_module_compiled):
                with self.subTest(value=value.hex(), backend=backend.__module__):
                    self.assertEqual(_bits(_execute(value, backend)), _bits(expected))

    def test_seeded_positive_finite_binary64_samples_match_decimal_oracle(self):
        for value in _seeded_values():
            expected = _decimal_sqrt_oracle(value)
            for backend in (execute_module, execute_module_compiled):
                with self.subTest(value=value.hex(), backend=backend.__module__):
                    self.assertEqual(_bits(_execute(value, backend)), _bits(expected))


if __name__ == "__main__":
    unittest.main()
