"""The browser verifier must reproduce the basic f64[] operations bit for bit."""
import random
import unittest

from nova import NovaError
from nova.receipt import digest, make_receipt
from nova.text import parse_text
from test_browser_f64 import random_float
from test_conformance_agreement import NODE, run_js

OPS = ("sum", "mean", "min", "max")


def program(op):
    return parse_text(f"module m\ngraph g {{\n input x: f64[]\n r: f64 = core.f64a.{op}(array: x)\n"
                      f" n: i32 = core.f64a.len(array: x)\n out r = r\n out n = n\n out x = x\n}}\n")


@unittest.skipUnless(NODE, "node is not installed")
class BrowserArrays(unittest.TestCase):
    def test_random_and_hard_sums(self):
        rng = random.Random(1074)
        arrays = [[1.0, 1e100, 1.0, -1e100], [0.1] * 10, [-0.0], [0.0, -0.0], [-0.0, 0.0], [5e-324] * 3,
                  [2.0**53, 1.0], [2.0**53, 1.0, 2.0**-60], [1, 2, 3]]
        arrays += [[rng.uniform(-1, 1) * 10.0 ** rng.randint(-30, 30) for _ in range(rng.randint(1, 40))]
                   for _ in range(200)]
        arrays += [[random_float(rng) for _ in range(rng.randint(1, 6))] for _ in range(200)]
        receipts = {}
        for i, x in enumerate(arrays):
            for op in OPS:
                try:
                    receipts[f"{i}-{op}"] = make_receipt(program(op), inputs={"x": x})
                except NovaError:
                    continue  # overflow: no receipt exists
        self.assertGreater(len(receipts), 1000)
        got = run_js(receipts)
        # "unsupported" is allowed only near overflow; a contradiction is never allowed.
        self.assertEqual({k: v for k, v in got.items() if v["status"] == "failed"}, {})
        self.assertGreater(sum(v["status"] == "verified" for v in got.values()), 0.9 * len(receipts))

    def test_mean_when_fsum_intermediates_overflow(self):
        arrays = {
            "same_sign": [1e308, 1e308],
            "cancellation_after_overflow": [1e308, 1e308, -1e308, -1e308],
            "large_magnitudes_fsum_safe": [1e308, -1e308, 1e308, -1e308],
            "large_magnitudes_fsum_safe_nonzero": [1e308, -1e308, 1e308, -1e308, 1.0],
            "tiny_residual_after_overflow": [1e308, 1e308, -1e308, -1e308, 1e-16],
        }
        receipts = {
            name: make_receipt(program("mean"), inputs={"x": values})
            for name, values in arrays.items()
        }
        got = run_js(receipts)
        self.assertEqual({name: result["status"] for name, result in got.items()},
                         {name: "verified" for name in receipts})

    def test_changed_sum_fails(self):
        receipt = make_receipt(program("sum"), inputs={"x": [0.1] * 10})
        receipt["result"]["r"] = 0.9999999999999999
        self.assertEqual(run_js({"forged": receipt})["forged"]["status"], "failed")


    def test_get_and_empty_sum(self):
        get_program = parse_text(
            "module m\ngraph g {\n input x: f64[]\n input i: i32\n"
            " value: f64 = core.f64a.get(array: x, index: i)\n out value = value\n}\n"
        )
        empty_sum_program = parse_text(
            "module m\ngraph g {\n input x: f64[]\n"
            " total: f64 = core.f64a.sum(array: x)\n"
            " count: i32 = core.f64a.len(array: x)\n out total = total\n out count = count\n}\n"
        )
        receipts = {
            "get_first": make_receipt(get_program, inputs={"x": [-0.0, 1.25, 3.5], "i": 0}),
            "get_last": make_receipt(get_program, inputs={"x": [-0.0, 1.25, 3.5], "i": 2}),
            "empty_sum": make_receipt(empty_sum_program, inputs={"x": []}),
        }
        got = run_js(receipts)
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "verified" for name in receipts},
        )


    def test_dot_matches_python_for_random_and_edge_arrays(self):
        from nova import NovaError
        rng = random.Random(0xD07)
        cases = [
            ([], []),
            ([1e16, 1.0, -1e16, 1.0], [1.0, 1.0, 1.0, 1.0]),
            ([0.1] * 10, [0.1] * 10),
            ([5e-324] * 3, [1.0] * 3),
            ([1e150, -1e150, 3.0], [1e-150, 1e-150, 7.0]),
            ([-0.0, 0.0], [1.0, -1.0]),
        ]
        cases += [
            ([rng.uniform(-1e4, 1e4) for _ in range(n)],
             [rng.uniform(-1e4, 1e4) for _ in range(n)])
            for n in range(1, 65)
        ]
        dot = parse_text(
            "module m\ngraph g {\n input left: f64[]\n input right: f64[]\n"
            " r: f64 = core.f64a.dot(left: left, right: right)\n out r = r\n}\n"
        )
        receipts = {}
        for i, (left, right) in enumerate(cases):
            try:
                receipts[str(i)] = make_receipt(dot, inputs={"left": left, "right": right})
            except NovaError:
                continue
        self.assertGreater(len(receipts), 50)
        got = run_js(receipts)
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "verified" for name in receipts},
        )


    def test_dot_browser_rejects_resealed_invalid_operands(self):
        dot = parse_text(
            "module m\\ngraph g {\\n input left: f64[]\\n input right: f64[]\\n"
            " r: f64 = core.f64a.dot(left: left, right: right)\\n out r = r\\n}\\n"
        )
        mismatched = make_receipt(dot, inputs={"left": [1.0], "right": [1.0]})
        mismatched["inputs"]["right"] = [1.0, 2.0]
        mismatched["digests"]["inputs"] = digest(mismatched["inputs"])

        overflowing = make_receipt(dot, inputs={"left": [1.0], "right": [1.0]})
        overflowing["inputs"] = {"left": [1e308], "right": [1e308]}
        overflowing["digests"]["inputs"] = digest(overflowing["inputs"])

        got = run_js({"mismatched": mismatched, "overflowing": overflowing})
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {"mismatched": "failed", "overflowing": "failed"},
        )

    def test_dot_rejects_different_lengths(self):
        from nova import NovaError
        dot = parse_text(
            "module m\ngraph g {\n input left: f64[]\n input right: f64[]\n"
            " r: f64 = core.f64a.dot(left: left, right: right)\n out r = r\n}\n"
        )
        with self.assertRaises(NovaError):
            make_receipt(dot, inputs={"left": [1.0], "right": [1.0, 2.0]})
