"""Digest agreement across implementations on the whole valid conformance corpus."""
import unittest

from nova.conformance import load_cases
from nova.core import NovaError
from nova.text import parse_text
from nova.receipt import digest, make_receipt, verify_receipt

from test_browser_verifier import NODE, ROOT, run_js


class CorpusAgreement(unittest.TestCase):
    def receipts(self):
        out, skipped = {}, []
        for case in load_cases(ROOT / "conformance"):
            if case.kind != "valid" or "result" not in case.expected:
                continue
            try:
                r = make_receipt(parse_text(case.path.read_text(encoding="utf-8")),
                                 case.expected.get("graph"), case.expected.get("inputs", {}))
            except NovaError:
                skipped.append(case.name)  # needs capabilities or similar: receipts are not defined for it
                continue
            out[case.name] = r
        return out, skipped

    def test_python_backends_agree_with_the_fixtures(self):
        receipts, _ = self.receipts()
        self.assertGreater(len(receipts), 20)
        for name, r in receipts.items():
            expected = load_expected(name)
            self.assertEqual(r["digests"]["result"], digest(expected), name)
            self.assertEqual(verify_receipt(r), [], name)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_browser_verifier_never_disagrees(self):
        receipts, _ = self.receipts()
        got = run_js(receipts)
        self.assertNotIn("failed", got.values(), {k: v for k, v in got.items() if v == "failed"})
        verified = [k for k, v in got.items() if v == "verified"]
        self.assertGreater(len(verified), 10, "too few cases are checked in the browser")
        print(f"\ncorpus: {len(receipts)} receipts, {len(verified)} verified in JS, "
              f"{len(receipts) - len(verified)} unsupported there (f64 etc.)")


def load_expected(name):
    import json
    return json.loads((ROOT / "conformance" / "valid" / f"{name}.expected.json").read_text(encoding="utf-8"))["result"]


if __name__ == "__main__":
    unittest.main()
