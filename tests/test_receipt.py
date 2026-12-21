import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nova.core import Limits, NovaError, load_module
from nova.receipt import canonical_json, make_receipt, sha256_of, verify_receipt

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "permutation-test.nova"
INPUTS = {"x": [1, 2, 3, 4, 5, 6, 7, 8], "y": [2.1, 1.9, 3.5, 3.9, 5.5, 5.1, 7.9, 7.2]}


class Receipts(unittest.TestCase):
    def setUp(self):
        self.module = load_module(EXAMPLE)
        self.receipt = make_receipt(self.module, None, INPUTS)

    def test_canonical_json_is_order_independent_and_strict(self):
        self.assertEqual(canonical_json({"b": 1, "a": [1.5, "é"]}), '{"a":[1.5,"\\u00e9"],"b":1}')
        self.assertEqual(sha256_of({"a": 1, "b": 2}), sha256_of({"b": 2, "a": 1}))
        with self.assertRaises(NovaError):
            canonical_json({"a": float("nan")})

    def test_roundtrip_verifies_and_records_trusted_base(self):
        outputs = verify_receipt(json.loads(json.dumps(self.receipt)), self.module)
        self.assertEqual(outputs, self.receipt["outputs"])
        self.assertAlmostEqual(outputs["correlation"], 0.9548446134922635, places=12)
        self.assertTrue(self.receipt["trusted_base"])

    def test_every_tamper_is_detected(self):
        def tampered(edit):
            receipt = copy.deepcopy(self.receipt)
            edit(receipt)
            return receipt
        edits = {
            "output": lambda r: r["outputs"].update(p_value=0.0001),
            "input": lambda r: r["inputs"]["x"].__setitem__(0, 9),
            "limits": lambda r: r["limits"].update(max_permutations=5),
            "graph": lambda r: r.update(graph="other"),
            "extra": lambda r: r.update(note="x"),
            "version": lambda r: r.update(nova_version="9.9.9"),
        }
        for name, edit in edits.items():
            with self.subTest(name), self.assertRaises(NovaError):
                verify_receipt(tampered(edit), self.module)

    def test_rehashed_forgery_still_fails_replay(self):
        forged = copy.deepcopy(self.receipt)
        forged["outputs"]["p_value"] = 0.0001
        forged["outputs_sha256"] = sha256_of(forged["outputs"])
        forged["receipt_sha256"] = sha256_of({k: v for k, v in forged.items() if k != "receipt_sha256"})
        with self.assertRaisesRegex(NovaError, "Replay mismatch"):
            verify_receipt(forged, self.module)

    def test_different_module_is_rejected(self):
        other = copy.deepcopy(self.module)
        other["graphs"][0]["nodes"][2]["attributes"]["value"] = 99
        with self.assertRaisesRegex(NovaError, "Module hash mismatch"):
            verify_receipt(self.receipt, other)

    def test_text_and_json_forms_share_a_hash(self):
        again = load_module(json.dumps(self.module))
        self.assertEqual(make_receipt(again, None, INPUTS)["receipt_sha256"], self.receipt["receipt_sha256"])

    def test_errors_and_effects_fail_closed(self):
        with self.assertRaises(NovaError):
            make_receipt(self.module, None, {"x": [1.0], "y": [1.0]})  # statistics need >= 3 points
        traced = load_module(ROOT / "conformance" / "valid" / "trace-ordered-chain.nova")
        with self.assertRaisesRegex(NovaError, "capabilities"):
            make_receipt(traced)
        with self.assertRaises(NovaError):
            make_receipt(self.module, None, INPUTS, Limits(max_permutations=5))

    def test_cli_write_and_verify(self):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": ""}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            base = [sys.executable, "-m", "nova.cli", str(EXAMPLE)]
            args = ["--input", "x=[1,2,3,4,5,6,7,8]", "--input", "y=[2.1,1.9,3.5,3.9,5.5,5.1,7.9,7.2]"]
            made = subprocess.run(base + args + ["--receipt", str(path)], capture_output=True, text=True, env=env)
            self.assertEqual(made.returncode, 0, made.stderr)
            ok = subprocess.run(base + ["--verify-receipt", str(path)], capture_output=True, text=True, env=env)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("receipt verified", ok.stdout)
            data = json.loads(path.read_text())
            data["outputs"]["p_value"] = 0.5
            path.write_text(json.dumps(data))
            bad = subprocess.run(base + ["--verify-receipt", str(path)], capture_output=True, text=True, env=env)
            self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
