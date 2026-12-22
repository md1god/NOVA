import copy
import shutil
import unittest

from nova.receipt import FORMAT, contract_outcome, digest, make_receipt, verify_receipt
from nova.core import NovaError
from nova.text import parse_text

from test_browser_verifier import NODE, run_js

SRC = """module c
graph main {
  input n: i32
  zero: i32 = const 0
  positive: bool = core.i32.gt(left: n, right: zero)
  require positive
  doubled: i32 = core.i32.add.checked(left: n, right: n)
  limit: i32 = const 100
  small: bool = core.i32.lt(left: doubled, right: limit)
  ensure small
  out result = doubled
}
"""


def receipt(n):
    return make_receipt(parse_text(SRC), inputs={"n": n})


def reseal(r):
    """Recompute every digest so only the semantic content can expose a forgery."""
    r["digests"] = {k: digest(r[k]) for k in ("module", "inputs", "result", "contracts")}
    return r


class ContractReceiptTests(unittest.TestCase):
    def test_holding_contract_is_recorded(self):
        r = receipt(7)
        self.assertEqual(r["format"], "nova.receipt/0.2")
        self.assertEqual(r["contracts"]["outcome"], "holds")
        self.assertEqual(verify_receipt(r), [])
        self.assertEqual(contract_outcome(r), "holds")

    def test_violated_ensure_is_a_verifiable_refutation(self):
        r = receipt(70)  # 140 >= 100: the program's own claim fails
        self.assertEqual(r["contracts"]["verdicts"], {"small": False})
        self.assertEqual(r["result"], {"result": 140})
        self.assertEqual(verify_receipt(r), [])
        self.assertEqual(contract_outcome(r), "violated")

    def test_violated_precondition_has_no_receipt(self):
        with self.assertRaises(NovaError):
            receipt(-5)

    def test_forged_verdict_is_rejected_even_when_resealed(self):
        r = receipt(70)
        r["contracts"] = {"ensures": ["small"], "verdicts": {"small": True}, "outcome": "holds"}
        self.assertTrue(verify_receipt(reseal(r)))

    def test_unsealed_tampering_is_rejected(self):
        r = receipt(70)
        r["contracts"]["outcome"] = "holds"
        self.assertTrue(verify_receipt(r))

    def test_downgrade_to_0_1_is_rejected(self):
        r = receipt(70)
        old = {k: r[k] for k in ("graph", "module", "inputs", "result", "backends")}
        old["format"] = FORMAT
        old["digests"] = {k: digest(old[k]) for k in ("module", "inputs", "result")}
        self.assertTrue(verify_receipt(old))

    def test_carrying_contracts_on_0_1_is_rejected(self):
        r = receipt(7)
        r["format"] = FORMAT
        self.assertTrue(verify_receipt(r))

    def test_receipt_without_contracts_is_unchecked(self):
        r = make_receipt(parse_text("module m\ngraph main {\n  input x: i32\n  out y = x\n}\n"), inputs={"x": 1})
        self.assertEqual(r["format"], FORMAT)
        self.assertEqual(contract_outcome(r), "none")

    def test_reserved_output_name_is_rejected(self):
        src = SRC.replace("out result = doubled", "out result = doubled\n  out ensure:small = small")
        with self.assertRaises(NovaError):
            make_receipt(parse_text(src), inputs={"n": 7})


@unittest.skipUnless(NODE, "node is not installed")
class BrowserContractReceiptTests(unittest.TestCase):
    def test_browser_agrees_on_verdicts(self):
        holds, violated = receipt(7), receipt(70)
        forged = receipt(70)
        forged["contracts"] = {"ensures": ["small"], "verdicts": {"small": True}, "outcome": "holds"}
        reseal(forged)
        got = run_js({"holds": holds, "violated": violated, "forged": forged})
        self.assertEqual(got, {"holds": "verified", "violated": "verified", "forged": "failed"})
        import json, subprocess, tempfile, pathlib
        root = pathlib.Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as tmp:
            outcomes = {}
            for name, r in (("holds", holds), ("violated", violated)):
                path = pathlib.Path(tmp) / f"{name}.json"
                path.write_text(json.dumps(r), encoding="utf-8")
                out = subprocess.run([NODE, str(root / "js" / "verify.mjs"), str(path)],
                                     capture_output=True, text=True, check=True)
                outcomes[name] = json.loads(out.stdout)["contracts"]
        self.assertEqual(outcomes, {"holds": "holds", "violated": "violated"})


if __name__ == "__main__":
    unittest.main()
