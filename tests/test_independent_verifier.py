import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch
from pathlib import Path

from nova.receipt import make_receipt

# Import the standalone verifier by path (no nova package import).
ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "tools" / "independent_verifier.py"


def load_verifier():
    import importlib.util

    spec = importlib.util.spec_from_file_location("independent_verifier", VERIFIER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


V = load_verifier()


# Real-shaped v0.1 receipt (small, replay-supported subset).
# This is the canonical add example: inputs x=40,y=2 -> sum=42.
ADD_RECEIPT_V01 = {
    "format": "nova.receipt/0.1",
    "graph": "main",
    "module": {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {
                        "id": "x",
                        "op": "core.input",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                    {
                        "id": "y",
                        "op": "core.input",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                    {
                        "id": "s",
                        "op": "core.i32.add.checked",
                        "version": 1,
                        "inputs": {"left": "x.value", "right": "y.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                ],
                "outputs": {"sum": "s.value"},
            }
        ],
        "module": "m",
    },
    "inputs": {"x": 40, "y": 2},
    "result": {"sum": 42},
    "digests": {
        "module": "ea232899f46a7ff7fce6330f0ba1032343515291ded67d346ece5c680ce52286",
        "inputs": "cd026d94e22ae64462c0e4d8552ae0dff478fd85e07c789b2d4d2e8c8720317c",
        "result": "82a984dda4159e2e94a3fd7b93727b2cba1a209537257f0df0d3d2f6fbb35a9b",
    },
    "backends": ["interpreter", "python"],
}


def make_trace_receipt_v03(x: int) -> dict:
    """Build a real-shaped v0.3 trace receipt using the verifier's own digest.

    The structure matches the observed NOVA trace receipt shape. Using the
    verifier's own canonical+digest is intentional: this tests internal
    consistency of this independent verifier, not cross-implementation agreement
    (cross-implementation agreement for saved receipts is covered separately).
    """
    module = {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {
                        "id": "x",
                        "op": "core.input",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                    {
                        "id": "t",
                        "op": "core.i32.trace",
                        "version": 1,
                        "inputs": {"value": "x.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                        "capability": "log",
                    },
                ],
                "outputs": {"v": "t.value"},
                "capabilities": {"log": "Trace.Write"},
            }
        ],
        "module": "e",
    }
    inputs = {"x": x}
    result = {"v": x}
    trusted_base = {
        "numericKernel": {"name": "nova.numeric", "version": "0.1.0"},
        "runtime": {"name": "cpython", "version": "3.13.7"},
        "validator": {"name": "nova.reference.validator", "version": "0.1.0"},
    }
    assumptions = [
        {
            "node": "t",
            "op": "core.i32.trace",
            "effects": ["trace.write"],
            "assumption": "host grants the declared capability and executes the effect; external effect output is outside this receipt",
        }
    ]
    receipt = {
        "format": "nova.receipt/0.3",
        "graph": "main",
        "module": module,
        "inputs": inputs,
        "result": result,
        "trustedBase": trusted_base,
        "assumptions": assumptions,
        "digests": {
            "module": V.digest(module),
            "inputs": V.digest(inputs),
            "result": V.digest(result),
            "trustedBase": V.digest(trusted_base),
            "assumptions": V.digest(assumptions),
        },
        "backends": ["interpreter", "python"],
    }
    return receipt


def make_trace_contract_receipt_v03(x: int) -> dict:
    """Real-shaped v0.3 trace+ensure receipt (supported replay subset)."""
    module = {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {
                        "id": "x",
                        "op": "core.input",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                    {
                        "id": "t",
                        "op": "core.i32.trace",
                        "version": 1,
                        "inputs": {"value": "x.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                        "capability": "log",
                    },
                    {
                        "id": "zero",
                        "op": "core.const",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {"value": 0},
                    },
                    {
                        "id": "positive",
                        "op": "core.i32.gt",
                        "version": 1,
                        "inputs": {"left": "t.value", "right": "zero.value"},
                        "outputs": {"value": "bool"},
                        "attributes": {},
                    },
                ],
                "outputs": {"v": "t.value"},
                "capabilities": {"log": "Trace.Write"},
                "ensures": ["positive"],
            }
        ],
        "module": "ec",
    }
    inputs = {"x": x}
    result = {"v": x}
    holds = x > 0
    contracts = {
        "ensures": ["positive"],
        "verdicts": {"positive": holds},
        "outcome": "holds" if holds else "violated",
    }
    trusted_base = {
        "numericKernel": {"name": "nova.numeric", "version": "0.1.0"},
        "runtime": {"name": "cpython", "version": "3.13.7"},
        "validator": {"name": "nova.reference.validator", "version": "0.1.0"},
    }
    assumptions = [
        {
            "node": "t",
            "op": "core.i32.trace",
            "effects": ["trace.write"],
            "assumption": "host grants the declared capability and executes the effect; external effect output is outside this receipt",
        }
    ]
    receipt = {
        "format": "nova.receipt/0.3",
        "graph": "main",
        "module": module,
        "inputs": inputs,
        "result": result,
        "contracts": contracts,
        "trustedBase": trusted_base,
        "assumptions": assumptions,
        "digests": {
            "module": V.digest(module),
            "inputs": V.digest(inputs),
            "result": V.digest(result),
            "contracts": V.digest(contracts),
            "trustedBase": V.digest(trusted_base),
            "assumptions": V.digest(assumptions),
        },
        "backends": ["interpreter", "python"],
    }
    return receipt


def make_i32_binop_receipt(op: str, left: int, right: int, out_name: str = "out") -> dict:
    """Real-shaped v0.1 receipt for a simple i32 binary op (standalone-built)."""
    if op == "core.i32.add.checked":
        value = left + right
    elif op == "core.i32.sub.checked":
        value = left - right
    elif op == "core.i32.mul.checked":
        value = left * right
    elif op == "core.i32.eq":
        value = (left == right)
    elif op == "core.i32.gt":
        value = (left > right)
    else:
        raise ValueError(op)
    module = {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "y", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "r", "op": op, "version": 1, "inputs": {"left": "x.value", "right": "y.value"}, "outputs": {"value": "i32" if isinstance(value, int) else "bool"}, "attributes": {}},
                ],
                "outputs": {out_name: "r.value"},
            }
        ],
        "module": "m",
    }
    inputs = {"x": left, "y": right}
    result = {out_name: value}
    return {
        "format": "nova.receipt/0.1",
        "graph": "main",
        "module": module,
        "inputs": inputs,
        "result": result,
        "digests": {"module": V.digest(module), "inputs": V.digest(inputs), "result": V.digest(result)},
        "backends": ["interpreter", "python"],
    }


class IndependentVerifierTests(unittest.TestCase):
    def test_v03_requires_only_receipt_without_contract_block_is_valid(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "requires_only",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "valid", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                ],
                "outputs": {"value": "x.value"},
                "requires": ["valid"],
                "capabilities": {"unused": "Trace.Write"},
            }],
        }
        receipt = make_receipt(module, "main", {"x": 7})
        self.assertEqual(receipt["format"], "nova.receipt/0.3")
        self.assertNotIn("contracts", receipt)
        self.assertEqual(V.verify_receipt(receipt), [])

    def test_v03_trace_assumptions_are_canonicalized_independently_of_graph_order(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "trace_order",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "z_trace", "op": "core.i32.trace", "version": 1,
                     "inputs": {"value": "x.value"}, "outputs": {"value": "i32"},
                     "attributes": {}, "capability": "log"},
                    {"id": "a_trace", "op": "core.i32.trace", "version": 1,
                     "inputs": {"value": "z_trace.value"}, "outputs": {"value": "i32"},
                     "attributes": {}, "capability": "log"},
                ],
                "outputs": {"value": "a_trace.value"},
                "capabilities": {"log": "Trace.Write"},
            }],
        }
        receipt = make_receipt(module, "main", {"x": 7})
        self.assertEqual(
            [item["node"] for item in receipt["assumptions"]], ["a_trace", "z_trace"]
        )
        self.assertEqual(V.verify_receipt(receipt), [])

    def test_add_receipt_passes_full_replay(self):
        self.assertEqual(V.verify_receipt(copy.deepcopy(ADD_RECEIPT_V01)), [])

    def test_tampered_result_rejected(self):
        bad = copy.deepcopy(ADD_RECEIPT_V01)
        bad["result"]["sum"] = 43
        problems = V.verify_receipt(bad)
        self.assertTrue(problems)
        self.assertTrue(any("Digest mismatch for result" in p for p in problems))

    def test_tampered_result_with_fixed_digest_rejected_by_replay(self):
        bad = copy.deepcopy(ADD_RECEIPT_V01)
        bad["result"]["sum"] = 43
        bad["digests"]["result"] = V.digest(bad["result"])
        problems = V.verify_receipt(bad)
        self.assertTrue(any("reproduce" in p.lower() for p in problems), problems)

    def test_tampered_input_rejected(self):
        bad = copy.deepcopy(ADD_RECEIPT_V01)
        bad["inputs"]["x"] = 41
        problems = V.verify_receipt(bad)
        self.assertTrue(any("Digest mismatch for inputs" in p for p in problems))

    def test_unknown_top_level_field_rejected(self):
        bad = copy.deepcopy(ADD_RECEIPT_V01)
        bad["future_meta"] = {"note": "hello"}
        self.assertEqual(V.verify_receipt(bad), ["Unknown receipt field 'future_meta'."])

    def test_bad_backends_rejected(self):
        bad = copy.deepcopy(ADD_RECEIPT_V01)
        bad["backends"] = ["interpreter"]
        self.assertEqual(V.verify_receipt(bad), ["'backends' must be exactly ['interpreter', 'python']."])

    def test_garbage_inputs_do_not_crash(self):
        for junk in (None, 5, [], {}, {"format": "nova.receipt/0.1"}):
            problems = V.verify_receipt(junk)
            self.assertTrue(problems)
            self.assertTrue(all(isinstance(p, str) for p in problems))

    def test_canonical_rejects_nan_inf(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(Exception):
                V.canonical(bad)

    def test_saved_v01_example_receipts_verify_digest_and_structure(self):
        # These are existing repository fixture receipts (v0.1). They contain ops
        # outside this prototype's replay subset, so this asserts digest+structure
        # verification passes and replay is explicitly skipped (documented limit).
        paths = sorted(ROOT.glob("examples/**/**/*.receipt.json"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            receipt = json.loads(path.read_text(encoding="utf-8"))
            problems = V.verify_receipt(receipt)
            self.assertEqual(problems, [], f"{path.as_posix()}: {problems}")

    def test_v03_trace_receipt_passes_full_replay(self):
        receipt = make_trace_receipt_v03(7)
        self.assertEqual(V.verify_receipt(receipt), [])

    def test_v03_trace_tampered_assumptions_with_recomputed_digest_rejected(self):
        bad = make_trace_receipt_v03(7)
        bad["assumptions"][0]["node"] = "other"
        bad["digests"]["assumptions"] = V.digest(bad["assumptions"])
        problems = V.verify_receipt(bad)
        self.assertTrue(problems)
        self.assertTrue(any("assumptions" in p.lower() for p in problems), problems)

    def test_failed_requires_never_verify_as_a_receipt(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "failed_require",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "x", "op": "core.input", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "valid", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                ],
                "outputs": {"value": "x.value"},
                "requires": ["valid"],
            }],
        }
        receipt = make_receipt(module, "main", {"x": 7})
        receipt["module"]["graphs"][0]["nodes"][1]["attributes"]["value"] = False
        receipt["digests"]["module"] = V.digest(receipt["module"])
        problems = V.verify_receipt(receipt)
        self.assertTrue(any("Precondition failed" in problem for problem in problems), problems)

    def test_v01_receipt_with_ensures_is_rejected(self):
        receipt = make_i32_binop_receipt("core.i32.eq", 5, 5)
        receipt["module"]["graphs"][0]["ensures"] = ["r"]
        receipt["digests"]["module"] = V.digest(receipt["module"])
        problems = V.verify_receipt(receipt)
        self.assertTrue(any("0.1 receipt cannot certify" in problem for problem in problems), problems)

    def test_v03_contract_verdicts_are_compared_not_only_outcome(self):
        bad = make_trace_contract_receipt_v03(2)
        bad["contracts"]["verdicts"]["positive"] = False
        bad["digests"]["contracts"] = V.digest(bad["contracts"])
        problems = V.verify_receipt(bad)
        self.assertTrue(any("ensure verdicts" in problem.lower() for problem in problems), problems)

    def test_v03_contract_ensure_list_is_compared(self):
        bad = make_trace_contract_receipt_v03(2)
        bad["contracts"]["ensures"] = []
        bad["digests"]["contracts"] = V.digest(bad["contracts"])
        problems = V.verify_receipt(bad)
        self.assertTrue(any("ensure declarations" in problem.lower() for problem in problems), problems)

    def test_v03_trace_contract_holds_and_violated(self):
        holds = make_trace_contract_receipt_v03(2)
        violated = make_trace_contract_receipt_v03(-2)
        self.assertEqual(V.verify_receipt(holds), [])
        self.assertEqual(V.verify_receipt(violated), [])

    def test_v03_contract_tampered_outcome_with_fixed_digest_rejected(self):
        bad = make_trace_contract_receipt_v03(-2)
        bad["contracts"]["outcome"] = "holds"
        bad["contracts"]["verdicts"]["positive"] = True
        bad["digests"]["contracts"] = V.digest(bad["contracts"])
        problems = V.verify_receipt(bad)
        self.assertTrue(any("contract" in p.lower() or "outcome" in p.lower() for p in problems), problems)

    def test_cli_verify_pass_and_fail(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.receipt.json"
            good.write_text(json.dumps(ADD_RECEIPT_V01), encoding="utf-8")
            bad = Path(td) / "bad.receipt.json"
            tampered = copy.deepcopy(ADD_RECEIPT_V01)
            tampered["result"]["sum"] = 99
            bad.write_text(json.dumps(tampered), encoding="utf-8")

            ok = subprocess.run([sys.executable, str(VERIFIER), "verify", str(good)], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("PASS", ok.stdout)

            bad_run = subprocess.run([sys.executable, str(VERIFIER), "verify", str(bad)], capture_output=True, text=True)
            self.assertEqual(bad_run.returncode, 1, bad_run.stdout + bad_run.stderr)
            self.assertIn("FAIL", bad_run.stdout)

    def test_replay_supports_sub_mul_eq(self):
        sub = make_i32_binop_receipt("core.i32.sub.checked", 7, 9)
        self.assertEqual(sub["result"]["out"], -2)
        self.assertEqual(V.verify_receipt(sub), [])

        mul = make_i32_binop_receipt("core.i32.mul.checked", -6, 7)
        self.assertEqual(mul["result"]["out"], -42)
        self.assertEqual(V.verify_receipt(mul), [])

        eq_true = make_i32_binop_receipt("core.i32.eq", 5, 5)
        self.assertEqual(eq_true["result"]["out"], True)
        self.assertEqual(V.verify_receipt(eq_true), [])

        eq_false = make_i32_binop_receipt("core.i32.eq", 5, 6)
        self.assertEqual(eq_false["result"]["out"], False)
        self.assertEqual(V.verify_receipt(eq_false), [])

    def test_replay_rejects_overflow_for_new_ops(self):
        # mul overflow: recompute digest to make it a "claimed" result; replay must fail.
        mul = make_i32_binop_receipt("core.i32.mul.checked", 2, 3)
        mul["inputs"] = {"x": 2**30, "y": 2}
        mul["result"] = {"out": 0}
        mul["digests"] = {"module": V.digest(mul["module"]), "inputs": V.digest(mul["inputs"]), "result": V.digest(mul["result"])}
        problems = V.verify_receipt(mul)
        self.assertTrue(any("overflow" in p.lower() or "replay failed" in p.lower() for p in problems), problems)

    def test_unsupported_op_is_reported_as_skip_not_pass(self):
        # digest+structure are valid but op is outside supported subset
        bad = make_i32_binop_receipt("core.i32.add.checked", 1, 2)
        bad["module"]["graphs"][0]["nodes"][2]["op"] = "core.i32.div.checked"
        bad["digests"]["module"] = V.digest(bad["module"])
        report = V.verify_receipt_report(bad)
        self.assertEqual(report["status"], "SKIP")
        self.assertTrue(any("replay skipped" in n for n in report["notes"]))

    def test_json_preflight_ignores_escaped_string_contents_and_whitespace(self):
        value = 'quoted "text", separators: , : ] } [ { backslash ' + chr(92) + '\nline and tab\t'
        payload = json.dumps({"note": value}, indent=2)
        with patch.object(V, "MAX_JSON_TOKENS", 3):
            self.assertEqual(V._load_json_strict(payload), {"note": value})

    def test_file_reader_rejects_byte_and_token_amplification(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            path.write_text('{"a":1,"b":2}', encoding="utf-8")
            with patch.object(V, "MAX_JSON_TOKENS", 3):
                with self.assertRaisesRegex(ValueError, "token limit"):
                    V._load_json_strict(V._read_json_text(path))
            with patch.object(V, "MAX_RECEIPT_BYTES", 4):
                with self.assertRaisesRegex(ValueError, "exceeds 4 bytes"):
                    V._read_json_text(path)

    def test_check_dir_caps_number_of_input_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "one.receipt.json").write_text("{}", encoding="utf-8")
            (root / "two.receipt.json").write_text("{}", encoding="utf-8")
            with patch.object(V, "MAX_RECEIPT_FILES", 1):
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    status = V.main(["check-dir", str(root)])
            self.assertEqual(status, 2)
            self.assertIn("more than 1 receipt files", stderr.getvalue())

    def test_check_dir_reports_pass_fail_skip(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            good = root / "good.receipt.json"
            good.write_text(json.dumps(ADD_RECEIPT_V01), encoding="utf-8")

            bad = root / "bad.receipt.json"
            tampered = copy.deepcopy(ADD_RECEIPT_V01)
            tampered["result"]["sum"] = 99
            bad.write_text(json.dumps(tampered), encoding="utf-8")

            skip = root / "skip.receipt.json"
            skip_obj = make_i32_binop_receipt("core.i32.add.checked", 1, 2)
            skip_obj["module"]["graphs"][0]["nodes"][2]["op"] = "core.i32.div.checked"
            skip_obj["digests"]["module"] = V.digest(skip_obj["module"])
            skip.write_text(json.dumps(skip_obj), encoding="utf-8")

            proc = subprocess.run([sys.executable, str(VERIFIER), "check-dir", str(root)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            out = proc.stdout
            self.assertIn("PASS ", out)
            self.assertIn("FAIL ", out)
            self.assertIn("SKIP ", out)
            self.assertIn("replay skipped", out)
            self.assertIn("Summary: PASS=1 FAIL=1 SKIP=1 TOTAL=3", out)

            # alias flag form
            proc2 = subprocess.run([sys.executable, str(VERIFIER), "--check-dir", str(root)], capture_output=True, text=True)
            self.assertEqual(proc2.returncode, 1, proc2.stdout + proc2.stderr)
            self.assertIn("Summary: PASS=1 FAIL=1 SKIP=1 TOTAL=3", proc2.stdout)


if __name__ == "__main__":
    unittest.main()
