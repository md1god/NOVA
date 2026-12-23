"""The browser verifier must reproduce scalar f64 receipts bit for bit."""
import json
import random
import struct
import unittest
import math

from nova import NovaError
from nova.receipt import make_receipt
from nova.text import parse_text
from test_conformance_agreement import NODE, run_js

OPS = ("add", "sub", "mul", "div")


def program(op):
    return parse_text(f"graph main {{\n input x: f64\n input y: f64\n r: f64 = core.f64.{op}(left: x, right: y)\n out r = r\n}}")

def unary_program(op):
    return parse_text(f"graph main {{\n input x: f64\n r: f64 = core.f64.{op}(value: x)\n out r = r\n}}")


def random_float(rng):
    while True:
        value = struct.unpack(">d", rng.getrandbits(64).to_bytes(8, "big"))[0]
        if math.isfinite(value):
            return value


@unittest.skipUnless(NODE, "node is not installed")
class BrowserF64(unittest.TestCase):
    def test_random_and_edge_values(self):
        rng = random.Random(20261222)
        edges = [0.0, -0.0, 1.0, 0.1, 1e-4, 1e-5, 1e15, 1e16, 1e21, 1e22, 5e-324, 1.7976931348623157e308]
        pairs = [(a, b) for a in edges for b in edges]
        pairs += [(random_float(rng), random_float(rng)) for _ in range(400)]
        pairs += [(rng.uniform(-1e6, 1e6), rng.uniform(-1e6, 1e6)) for _ in range(400)]
        receipts = {}
        for i, (x, y) in enumerate(pairs):
            try:
                receipts[str(i)] = make_receipt(program(OPS[i % 4]), inputs={"x": x, "y": y})
            except NovaError:
                continue  # overflow or division by zero: no receipt exists
        self.assertGreater(len(receipts), 500)
        wrong = {k: v for k, v in run_js(receipts).items() if v["status"] != "verified"}
        self.assertEqual(wrong, {})

    def test_sqrt_random_and_edge_values(self):
        rng = random.Random(20261223)
        min_normal = float.fromhex("0x1.0p-1022")
        max_finite = float.fromhex("0x1.fffffffffffffp+1023")
        edges = [
            -0.0, 0.0, math.nextafter(0.0, 1.0),
            math.nextafter(min_normal, 0.0), min_normal,
            0.25, math.nextafter(1.0, 0.0), 1.0, math.nextafter(1.0, math.inf),
            math.nextafter(2.0, 0.0), 2.0, math.nextafter(2.0, math.inf),
            math.nextafter(4.0, 0.0), 4.0, math.nextafter(4.0, math.inf),
            math.ldexp(1.0, 1023), max_finite,
        ]
        values = edges + [abs(random_float(rng)) for _ in range(600)]
        module = unary_program("sqrt")
        receipts = {
            str(i): make_receipt(module, inputs={"x": value})
            for i, value in enumerate(values)
        }
        wrong = {k: v for k, v in run_js(receipts).items() if v["status"] != "verified"}
        self.assertEqual(wrong, {})

    def test_changed_result_fails(self):
        receipt = make_receipt(program("add"), inputs={"x": 0.1, "y": 0.2})
        forged = json.loads(json.dumps(receipt))
        forged["result"]["r"] = 0.3
        self.assertEqual(run_js({"forged": forged})["forged"]["status"], "failed")
