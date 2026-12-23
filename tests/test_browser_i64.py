"""The browser verifier must agree with Python on i64 arithmetic and bounded loops."""
import json
import random
import unittest
from pathlib import Path

from nova import NovaError
from nova.receipt import digest, make_receipt
from nova.text import parse_text
from test_conformance_agreement import NODE, run_js

ROOT = Path(__file__).resolve().parent.parent
LOW, HIGH = -(2**63), 2**63 - 1


def program(op):
    return parse_text(f"module m\ngraph g {{\n input x: i64\n input y: i64\n"
                      f" r: i64 = core.i64.{op}.checked(left: x, right: y)\n out r = r\n}}\n")


@unittest.skipUnless(NODE, "node is not installed")
class BrowserI64(unittest.TestCase):
    def test_arithmetic_and_overflow(self):
        rng = random.Random(64)
        edges = [LOW, LOW + 1, -(2**53) - 1, -1, 0, 1, 2**31, 2**53 - 1, 2**53, 2**53 + 1, HIGH]
        pairs = [(a, b) for a in edges for b in edges]
        pairs += [(rng.randint(LOW, HIGH), rng.randint(-1000, 1000)) for _ in range(200)]
        good, bad = {}, {}
        for i, (x, y) in enumerate(pairs):
            module = program(("add", "sub", "mul", "div", "rem")[i % 5])
            inputs = {"x": x, "y": y}
            try:
                good[str(i)] = make_receipt(module, inputs=inputs)
            except NovaError:
                bad[f"bad{i}"] = {"format": "nova.receipt/0.1", "graph": "g", "module": module, "inputs": inputs,
                                  "result": {"r": 0}, "digests": {"module": digest(module),
                                  "inputs": digest(inputs), "result": digest({"r": 0})}}
        self.assertGreater(len(good), 100)
        self.assertGreater(len(bad), 10)
        got = run_js({**good, **bad})
        self.assertEqual({k: got[k] for k in good if got[k]["status"] != "verified"}, {})
        self.assertEqual({k for k in bad if got[k]["status"] != "failed"}, set())

    def test_comparisons_and_explicit_casts(self):
        receipts = {}
        for op in ("eq", "ne", "lt", "le", "gt", "ge"):
            src = (f"module m\ngraph g {{\n input x: i64\n input y: i64\n"
                   f" r: bool = core.i64.{op}(left: x, right: y)\n out r = r\n}}\n")
            receipts[op] = make_receipt(parse_text(src), inputs={"x": HIGH, "y": LOW})

        up = parse_text("module m\ngraph g {\n input x: i32\n r: i64 = core.i32.to_i64(value: x)\n out r = r\n}\n")
        down = parse_text("module m\ngraph g {\n input x: i64\n r: i32 = core.i64.to_i32.checked(value: x)\n out r = r\n}\n")
        receipts["to_i64"] = make_receipt(up, inputs={"x": -(2**31)})
        receipts["to_i32"] = make_receipt(down, inputs={"x": 2**31 - 1})
        got = run_js(receipts)
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "verified" for name in receipts},
        )

    def test_loop_receipts(self):
        claim = make_receipt(str(ROOT / "examples" / "collatz_claim.nova"), "main", {"start": 837799})
        holds = make_receipt(str(ROOT / "examples" / "nicomachus.nova"), "main")
        forged = json.loads(json.dumps(claim))
        forged["result"]["steps"] = 399
        forged["digests"]["result"] = digest(forged["result"])
        got = run_js({"claim": claim, "holds": holds, "forged": forged})
        self.assertEqual((got["claim"]["status"], got["claim"]["contracts"]), ("verified", "violated"))
        self.assertEqual((got["holds"]["status"], got["holds"]["contracts"]), ("verified", "holds"))
        self.assertEqual(got["forged"]["status"], "failed")
