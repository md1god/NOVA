"""Regression tests for browser/Python receipt-verifier disagreements."""
import json
import subprocess
import unittest

from nova.receipt import digest, make_receipt, verify_receipt
from nova.text import parse_text
from test_conformance_agreement import NODE, ROOT, run_js

EXACT_BOUNDARY = 2**53
WIDE = EXACT_BOUNDARY + 1
RAW_JS = """import {verifyReceiptText} from %s;
let s = ""; for await (const c of process.stdin) s += c;
const out = {};
for (const [k, v] of Object.entries(JSON.parse(s))) out[k] = await verifyReceiptText(v);
console.log(JSON.stringify(out));
"""


def _loop_receipt():
    return make_receipt(str(ROOT / "examples" / "collatz_loop.nova"), "main", {"start": 3})


def _reseal_module(receipt):
    receipt["digests"]["module"] = digest(receipt["module"])


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise AssertionError(f"expected one occurrence of {old!r}, got {source.count(old)}")
    return source.replace(old, new, 1)


def run_js_raw(receipts):
    script = RAW_JS % json.dumps((ROOT / "web" / "nova-verify.mjs").as_uri())
    done = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
        input=json.dumps(receipts),
    )
    return json.loads(done.stdout)


@unittest.skipUnless(NODE, "node is not installed")
class BrowserContradictions(unittest.TestCase):
    def test_array_node_in_loop_body_is_rejected(self):
        receipt = _loop_receipt()
        body = next(g for g in receipt["module"]["graphs"] if g["name"] == "step")
        body["nodes"].append({
            "id": "array_work",
            "op": "core.const",
            "version": 1,
            "inputs": {},
            "outputs": {"value": "f64[]"},
            "attributes": {"value": [1.0]},
        })
        _reseal_module(receipt)
        self.assertTrue(verify_receipt(receipt))
        verdict = run_js({"array_body": receipt})["array_body"]
        self.assertEqual(verdict["status"], "failed", verdict)

    def test_array_loop_state_is_rejected(self):
        receipt = _loop_receipt()
        graphs = receipt["module"]["graphs"]
        main = next(g for g in graphs if g["name"] == "main")
        loop = next(n for n in main["nodes"] if n["op"] == "core.loop.fold")
        main["nodes"].append({
            "id": "array_seed",
            "op": "core.const",
            "version": 1,
            "inputs": {},
            "outputs": {"value": "f64[]"},
            "attributes": {"value": [1.0]},
        })
        # Keep the body itself scalar; the array enters only through the loop state.
        loop["inputs"]["n"] = "array_seed.value"
        _reseal_module(receipt)
        self.assertTrue(verify_receipt(receipt))
        verdict = run_js({"array_state": receipt})["array_state"]
        self.assertEqual(verdict["status"], "failed", verdict)

    def test_wide_integers_in_f64_positions_are_unsupported_not_failed(self):
        scalar_input = parse_text(
            "module m\ngraph g {\n input x: f64\n out x = x\n}\n"
        )
        scalar_constant = parse_text(
            "module m\ngraph g {\n x: f64 = const 0\n out x = x\n}\n"
        )
        array_input = parse_text(
            "module m\ngraph g {\n input x: f64[]\n out x = x\n}\n"
        )
        array_constant = parse_text(
            "module m\ngraph g {\n x: f64[] = const [0]\n out x = x\n}\n"
        )
        scalar_constant["graphs"][0]["nodes"][0]["attributes"]["value"] = WIDE
        array_constant["graphs"][0]["nodes"][0]["attributes"]["value"] = [WIDE]
        receipts = {
            "scalar_input": make_receipt(scalar_input, inputs={"x": WIDE}),
            "scalar_constant": make_receipt(scalar_constant),
            "array_input": make_receipt(array_input, inputs={"x": [WIDE]}),
            "array_constant": make_receipt(array_constant),
        }
        for receipt in receipts.values():
            self.assertEqual(verify_receipt(receipt), [])
        got = run_js(receipts)
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "unsupported" for name in receipts},
        )

    def test_exact_f64_integer_boundary_is_supported(self):
        scalar_input = parse_text(
            "module m\\ngraph g {\\n input x: f64\\n out x = x\\n}\\n"
        )
        scalar_constant = parse_text(
            "module m\\ngraph g {\\n x: f64 = const 0\\n out x = x\\n}\\n"
        )
        array_input = parse_text(
            "module m\\ngraph g {\\n input x: f64[]\\n out x = x\\n}\\n"
        )
        array_constant = parse_text(
            "module m\\ngraph g {\\n x: f64[] = const [0]\\n out x = x\\n}\\n"
        )
        receipts = {
            "scalar_input_pos": make_receipt(scalar_input, inputs={"x": EXACT_BOUNDARY}),
            "scalar_input_neg": make_receipt(scalar_input, inputs={"x": -EXACT_BOUNDARY}),
            "scalar_constant_pos": make_receipt(scalar_constant),
            "scalar_constant_neg": make_receipt(scalar_constant),
            "array_input": make_receipt(array_input, inputs={"x": [EXACT_BOUNDARY, -EXACT_BOUNDARY]}),
            "array_constant": make_receipt(array_constant),
        }
        receipts["scalar_constant_pos"]["module"]["graphs"][0]["nodes"][0]["attributes"]["value"] = EXACT_BOUNDARY
        receipts["scalar_constant_neg"]["module"]["graphs"][0]["nodes"][0]["attributes"]["value"] = -EXACT_BOUNDARY
        receipts["array_constant"]["module"]["graphs"][0]["nodes"][0]["attributes"]["value"] = [
            EXACT_BOUNDARY, -EXACT_BOUNDARY
        ]
        # Rebuild receipts after setting exact integer constants so their digests are correct.
        receipts["scalar_constant_pos"] = make_receipt(
            {**scalar_constant, "graphs": [{**scalar_constant["graphs"][0],
             "nodes": [{**scalar_constant["graphs"][0]["nodes"][0],
                        "attributes": {"value": EXACT_BOUNDARY}}]}]}
        )
        receipts["scalar_constant_neg"] = make_receipt(
            {**scalar_constant, "graphs": [{**scalar_constant["graphs"][0],
             "nodes": [{**scalar_constant["graphs"][0]["nodes"][0],
                        "attributes": {"value": -EXACT_BOUNDARY}}]}]}
        )
        receipts["array_constant"] = make_receipt(
            {**array_constant, "graphs": [{**array_constant["graphs"][0],
             "nodes": [{**array_constant["graphs"][0]["nodes"][0],
                        "attributes": {"value": [EXACT_BOUNDARY, -EXACT_BOUNDARY]}}]}]}
        )
        for receipt in receipts.values():
            self.assertEqual(verify_receipt(receipt), [])
        got = run_js({name: receipt for name, receipt in receipts.items()})
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "verified" for name in receipts},
        )

    def test_integer_negative_zero_matches_python_but_float_negative_zero_is_preserved(self):
        scalar_program = parse_text(
            "module m\ngraph g {\n input x: f64\n out x = x\n}\n"
        )
        array_program = parse_text(
            "module m\ngraph g {\n input x: f64[]\n out x = x\n}\n"
        )
        scalar_const_program = parse_text(
            "module m\ngraph g {\n x: f64 = const 0\n out x = x\n}\n"
        )
        array_const_program = parse_text(
            "module m\ngraph g {\n x: f64[] = const [0]\n out x = x\n}\n"
        )

        scalar_input = json.dumps(
            make_receipt(scalar_program, inputs={"x": 0}), separators=(",", ":")
        )
        scalar_input = _replace_once(scalar_input, '"inputs":{"x":0}', '"inputs":{"x":-0}')
        array_input = json.dumps(
            make_receipt(array_program, inputs={"x": [0]}), separators=(",", ":")
        )
        array_input = _replace_once(array_input, '"inputs":{"x":[0]}', '"inputs":{"x":[-0]}')
        scalar_constant = json.dumps(
            make_receipt(scalar_const_program), separators=(",", ":")
        )
        scalar_constant = _replace_once(
            scalar_constant, '"attributes":{"value":0}', '"attributes":{"value":-0}'
        )
        array_constant = json.dumps(
            make_receipt(array_const_program), separators=(",", ":")
        )
        array_constant = _replace_once(
            array_constant, '"attributes":{"value":[0]}', '"attributes":{"value":[-0]}'
        )

        float_input = json.dumps(
            make_receipt(scalar_program, inputs={"x": -0.0}), separators=(",", ":")
        )
        float_array_input = json.dumps(
            make_receipt(array_program, inputs={"x": [-0.0]}), separators=(",", ":")
        )
        raw = {
            "integer_scalar_input": scalar_input,
            "integer_array_input": array_input,
            "integer_scalar_constant": scalar_constant,
            "integer_array_constant": array_constant,
            "float_scalar_input": float_input,
            "float_array_input": float_array_input,
        }
        for receipt_text in raw.values():
            self.assertEqual(verify_receipt(json.loads(receipt_text)), [])
        got = run_js_raw(raw)
        self.assertEqual(
            {name: result["status"] for name, result in got.items()},
            {name: "verified" for name in raw},
        )
