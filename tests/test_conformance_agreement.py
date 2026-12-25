"""The browser verifier must agree with the Python runtimes on the whole conformance corpus.

"unsupported" is an allowed answer (floats, arrays, effects); a wrong verdict is not.
"""
import json
import pathlib
import shutil
import subprocess
import unittest

from nova import NovaError
from nova.conformance import load_cases
from nova.core import load_module
from nova.receipt import digest, make_receipt, verify_receipt
from nova.text import parse_text

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
JS = """import {verifyReceiptText} from %s;
let s = ""; for await (const c of process.stdin) s += c;
const out = {};
for (const [k, v] of Object.entries(JSON.parse(s))) out[k] = await verifyReceiptText(v);
console.log(JSON.stringify(out));"""
NOT_REPRODUCED = "does not reproduce"


def run_js(receipts):
    script = JS % json.dumps((ROOT / "web" / "nova-verify.mjs").as_uri())
    done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                          check=True, input=json.dumps({k: json.dumps(v) for k, v in receipts.items()}))
    return json.loads(done.stdout)


@unittest.skipUnless(NODE, "node is not installed")
class CorpusAgreement(unittest.TestCase):
    def test_valid_cases(self):
        receipts = {}
        for case in load_cases(ROOT / "conformance"):
            if case.kind != "valid" or case.expected.get("grants"):
                continue  # receipts are only made for graphs that need no capabilities
            try:
                receipt = make_receipt(case.path, case.expected.get("graph"), case.expected.get("inputs", {}))
            except NovaError:
                continue  # e.g. a declared but ungranted capability
            self.assertEqual(receipt["result"], case.expected["result"], case.name)
            self.assertEqual(verify_receipt(receipt), [], case.name)
            receipts[case.name] = receipt
        results = run_js(receipts)
        wrong = {k: v["problems"] for k, v in results.items() if v["status"] == "failed"}
        self.assertEqual(wrong, {})
        self.assertGreater(sum(v["status"] == "verified" for v in results.values()), 0)

    def test_matrix_operations_replay_in_browser(self):
        module = parse_text("""module matrix_browser
 graph main {
  input matrix: f64[]
  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  columns: i32 = const 3
  inner: i32 = const 3
  transposed: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  product: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out transposed = transposed
  out product = product
 }
""")
        inputs = {"matrix": [1, 2, 3, 4, 5, 6], "left": [1e308, 1e308, -1e308, 4, 5, 6],
                  "right": [1, 0, 0, 1, 0, 0, 1, 0, 0]}
        receipt = make_receipt(module, "main", inputs)
        verdict = run_js({"matrix": receipt})["matrix"]
        self.assertEqual(verdict["status"], "verified", verdict["problems"])
    def test_power_and_mde_are_unsupported_in_browser(self):
        module = parse_text("""module power_browser
 graph main {
  input n1: i32
  input n2: i32
  input p1: f64
  input p2: f64
  input target_power: f64
  input resamples: i32
  input seed: i32
  input alpha: f64
  power: f64 = core.stats.power.two_proportion(n1: n1, n2: n2, p1: p1, p2: p2, resamples: resamples, seed: seed, alpha: alpha)
  mde: f64 = core.stats.mde.two_proportion(n1: n1, n2: n2, p1: p1, target_power: target_power, resamples: resamples, seed: seed, alpha: alpha)
  out power = power
  out mde = mde
 }
""")
        inputs = {"n1": 20, "n2": 20, "p1": 0.2, "p2": 0.8,
                  "target_power": 0.5, "resamples": 100, "seed": 7, "alpha": 0.05}
        receipt = make_receipt(module, "main", inputs)
        verdict = run_js({"power": receipt})["power"]
        self.assertEqual(verdict["status"], "unsupported", verdict["problems"])

    def test_invalid_cases_are_never_accepted(self):
        receipts = {}
        for case in load_cases(ROOT / "conformance"):
            if case.kind != "invalid":
                continue
            try:
                module = load_module(case.path)
            except NovaError:
                continue  # rejected by the parser: there is no graph to hand to the verifier
            graph = module["graphs"][0]
            ensured = bool(graph.get("ensures"))
            inputs = case.expected["inputs"]
            receipt = {"format": "nova.receipt/0.2" if ensured else "nova.receipt/0.1",
                       "graph": graph["name"], "module": module, "inputs": inputs, "result": {},
                       "digests": {}}
            if ensured:
                receipt["contracts"] = {}
            for key in ("module", "inputs", "result") + (("contracts",) if ensured else ()):
                try:
                    receipt["digests"][key] = digest(receipt[key])
                except NovaError:
                    break
            else:
                receipts[case.name] = receipt
        for name, verdict in run_js(receipts).items():
            with self.subTest(name):
                self.assertNotEqual(verdict["status"], "verified")
                # A mismatch alone would mean the verifier ran a program that Python rejects.
                self.assertFalse(verdict["status"] == "failed" and
                                 all(NOT_REPRODUCED in p for p in verdict["problems"]), verdict["problems"])
