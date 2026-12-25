import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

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


class IndependentVerifierTests(unittest.TestCase):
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
        self.assertTrue(any("outcome" in p.lower() or "reproduce" in p.lower() for p in problems), problems)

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
            self.assertIn("VERIFIED", ok.stdout)

            bad_run = subprocess.run([sys.executable, str(VERIFIER), "verify", str(bad)], capture_output=True, text=True)
            self.assertEqual(bad_run.returncode, 1, bad_run.stdout + bad_run.stderr)
            self.assertIn("FAILED", bad_run.stdout)


if __name__ == "__main__":
    unittest.main()
