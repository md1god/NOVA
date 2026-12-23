"""Independent exact-rational oracle checks for NOVA scalar f64 operations.

For finite binary64 inputs, add/sub/mul/div have exact rational results. The oracle
computes those exact results with ``fractions.Fraction`` and rounds once through
Python's correctly rounded Fraction-to-float conversion, with explicit IEEE signed-zero
handling. It is independent of the floating-point operations under test.

This is regression/differential evidence for the tested finite inputs, not a proof over
all binary64 values.
"""
import math
import random
import struct
import unittest
from fractions import Fraction

from nova.core import NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

BINARY_OPS = ("add", "sub", "mul", "div")
COMPARE_OPS = ("eq", "ne", "lt", "le", "gt", "ge")
UNARY_OPS = ("neg", "abs")
MIN_NORMAL = float.fromhex("0x1.0000000000000p-1022")
MAX_FINITE = float.fromhex("0x1.fffffffffffffp+1023")


def _bits(value):
    return struct.pack(">d", value)


def _bits_hex(value):
    return _bits(value).hex()


def _negative(value):
    return math.copysign(1.0, value) < 0


def _oracle_binary(op, left, right):
    """Return the correctly rounded binary64 result, or raise on zero divisor/overflow."""
    a, b = Fraction(left), Fraction(right)
    if op == "add":
        exact = a + b
        if exact == 0:
            # IEEE 754 round-to-nearest: only (-0) + (-0) yields -0.
            return -0.0 if left == 0 and right == 0 and _negative(left) and _negative(right) else 0.0
    elif op == "sub":
        exact = a - b
        if exact == 0:
            # IEEE 754 round-to-nearest: only (-0) - (+0) yields -0.
            return -0.0 if left == 0 and right == 0 and _negative(left) and not _negative(right) else 0.0
    elif op == "mul":
        exact = a * b
        if exact == 0:
            return -0.0 if _negative(left) ^ _negative(right) else 0.0
    elif op == "div":
        if b == 0:
            raise ZeroDivisionError("division by zero")
        exact = a / b
        if exact == 0:
            return -0.0 if _negative(left) ^ _negative(right) else 0.0
    else:
        raise ValueError(f"unknown binary operation {op!r}")

    # Fraction.__float__ is correctly rounded and raises OverflowError.
    result = float(exact)
    if not math.isfinite(result):
        raise OverflowError("non-finite result")
    if result == 0.0:
        # A nonzero exact product/quotient that underflows keeps its IEEE sign.
        result = -0.0 if _negative(left) ^ _negative(right) else 0.0
    return result


def _oracle_comparison(op, left, right):
    a, b = Fraction(left), Fraction(right)
    if op == "eq":
        return a == b
    if op == "ne":
        return a != b
    if op == "lt":
        return a < b
    if op == "le":
        return a <= b
    if op == "gt":
        return a > b
    if op == "ge":
        return a >= b
    raise ValueError(f"unknown comparison {op!r}")


def _oracle_unary(op, value):
    raw = struct.unpack(">Q", struct.pack(">d", value))[0]
    if op == "neg":
        raw ^= 1 << 63
    elif op == "abs":
        raw &= ~(1 << 63)
    else:
        raise ValueError(f"unknown unary operation {op!r}")
    return struct.unpack(">d", struct.pack(">Q", raw))[0]


def _curated_pairs():
    return [
        # All signed-zero pairs.
        (left, right)
        for left in (0.0, -0.0)
        for right in (0.0, -0.0)
    ] + [
        (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (-1.0, -1.0),
        (0.1, 0.2), (0.1, 0.3), (1.0, 3.0), (1.0, 10.0), (-1.0, 10.0),
        # Subnormal values, including underflow in multiplication and division.
        (5e-324, 0.5), (-5e-324, 0.5), (5e-324, -0.5), (-5e-324, -0.5),
        (5e-324, 2.0), (-5e-324, 2.0), (1.0, 5e-324), (-1.0, 5e-324),
        (MIN_NORMAL, 0.5), (MIN_NORMAL, 1.0), (MIN_NORMAL, -2.0),
        # Largest finite values and overflow boundaries.
        (MAX_FINITE, 2.0), (MAX_FINITE, -2.0), (MAX_FINITE, 0.5),
        (MAX_FINITE, 0.5000000000000001), (MAX_FINITE, MAX_FINITE),
        (MAX_FINITE, -MAX_FINITE), (MAX_FINITE, 1.0), (1.0, MAX_FINITE),
        (float(2**53), 1.0), (float(2**53), 3.0), (float(2**53), -1.0),
        # Zero divisors and exact cancellation.
        (1.0, 0.0), (-1.0, 0.0), (1.0, -0.0), (-1.0, -0.0),
        (MAX_FINITE, MIN_NORMAL), (MIN_NORMAL, MAX_FINITE),
    ]


def _seeded_pairs(count=128):
    rng = random.Random(0x46503634)  # "F064"
    pairs = []
    while len(pairs) < count:
        raw = rng.getrandbits(64)
        left = struct.unpack(">d", raw.to_bytes(8, "big"))[0]
        if not math.isfinite(left):
            continue
        mode = len(pairs) % 4
        if mode == 0:
            right = -left
        elif mode == 1:
            right = left
        else:
            raw = rng.getrandbits(64)
            right = struct.unpack(">d", raw.to_bytes(8, "big"))[0]
            if not math.isfinite(right):
                continue
        pairs.append((left, right))
    return pairs


def _all_pairs():
    seen = set()
    pairs = []
    for left, right in _curated_pairs() + _seeded_pairs():
        key = (_bits(left), _bits(right))
        if key not in seen:
            seen.add(key)
            pairs.append((left, right))
    return pairs


def _unique_values(pairs):
    seen = set()
    values = []
    for left, right in pairs:
        for value in (left, right):
            bits = _bits(value)
            if bits not in seen:
                seen.add(bits)
                values.append(value)
    return values


def _modules():
    modules = {}
    for op in BINARY_OPS:
        modules[op] = parse_text(
            "module f64_oracle\n"
            "graph main {\n"
            "  input x: f64\n"
            "  input y: f64\n"
            f"  r: f64 = core.f64.{op}(left: x, right: y)\n"
            "  out r = r\n"
            "}\n"
        )
    for op in COMPARE_OPS:
        modules["cmp." + op] = parse_text(
            "module f64_oracle\n"
            "graph main {\n"
            "  input x: f64\n"
            "  input y: f64\n"
            f"  r: bool = core.f64.{op}(left: x, right: y)\n"
            "  out r = r\n"
            "}\n"
        )
    for op in UNARY_OPS:
        modules[op] = parse_text(
            "module f64_oracle\n"
            "graph main {\n"
            "  input x: f64\n"
            f"  r: f64 = core.f64.{op}(value: x)\n"
            "  out r = r\n"
            "}\n"
        )
    return modules


class F64Oracle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = _modules()

    def _run(self, backend, name, inputs):
        return backend(self.modules[name], None, None, inputs)

    def _check_pair(self, left, right):
        inputs = {"x": left, "y": right}
        label = f"left={left.hex()} right={right.hex()}"
        for op in BINARY_OPS:
            try:
                expected = _oracle_binary(op, left, right)
            except (OverflowError, ZeroDivisionError):
                for backend in (execute_module, execute_module_compiled):
                    with self.subTest(op=op, pair=label, backend=backend.__module__):
                        with self.assertRaises(NovaError):
                            self._run(backend, op, inputs)
            else:
                for backend in (execute_module, execute_module_compiled):
                    with self.subTest(op=op, pair=label, backend=backend.__module__):
                        actual = self._run(backend, op, inputs)["r"]
                        self.assertEqual(_bits(actual), _bits(expected), label)
        for op in COMPARE_OPS:
            expected = _oracle_comparison(op, left, right)
            for backend in (execute_module, execute_module_compiled):
                with self.subTest(op="cmp." + op, pair=label, backend=backend.__module__):
                    actual = self._run(backend, "cmp." + op, inputs)["r"]
                    self.assertEqual(actual, expected, label)

    def _check_unary(self, value):
        label = f"value={value.hex()}"
        for op in UNARY_OPS:
            expected = _oracle_unary(op, value)
            for backend in (execute_module, execute_module_compiled):
                with self.subTest(op=op, value=label, backend=backend.__module__):
                    actual = self._run(backend, op, {"x": value})["r"]
                    self.assertEqual(_bits(actual), _bits(expected), label)

    def test_curated_binary64_edges_match_rational_oracle(self):
        pairs = _curated_pairs()
        for left, right in pairs:
            self._check_pair(left, right)
        for value in _unique_values(pairs):
            self._check_unary(value)

    def test_seeded_binary64_pairs_match_rational_oracle(self):
        pairs = _seeded_pairs()
        for left, right in pairs:
            self._check_pair(left, right)
        for value in _unique_values(pairs):
            self._check_unary(value)


if __name__ == "__main__":
    unittest.main()
