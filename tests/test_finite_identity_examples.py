import unittest
from pathlib import Path

from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent


class FiniteIdentityExamples(unittest.TestCase):
    def test_odd_square_identity_holds_and_replays(self):
        source = (ROOT / "examples" / "odd_square_identity.nova").read_text(encoding="utf-8")
        receipt = make_receipt(parse_text(source), "main")
        self.assertEqual(receipt["contracts"]["outcome"], "holds")
        self.assertEqual(receipt["result"], {"holds": True})
        self.assertEqual(verify_receipt(receipt), [])

    def test_odd_square_identity_wrong_relation_is_refuted(self):
        source = (ROOT / "examples" / "odd_square_identity.nova").read_text(encoding="utf-8")
        wrong = source.replace("core.i64.eq(left: next_sum, right: square)",
                               "core.i64.lt(left: next_sum, right: square)")
        self.assertNotEqual(wrong, source)
        receipt = make_receipt(parse_text(wrong), "main")
        self.assertEqual(receipt["contracts"]["outcome"], "violated")

    def test_gauss_sum_identity_holds_and_replays(self):
        source = (ROOT / "examples" / "gauss_sum_identity.nova").read_text(encoding="utf-8")
        receipt = make_receipt(parse_text(source), "main")
        self.assertEqual(receipt["contracts"]["outcome"], "holds")
        self.assertEqual(receipt["result"], {"holds": True})
        self.assertEqual(verify_receipt(receipt), [])

    def test_gauss_sum_identity_wrong_relation_is_refuted(self):
        source = (ROOT / "examples" / "gauss_sum_identity.nova").read_text(encoding="utf-8")
        wrong = source.replace("core.i64.eq(left: next_total, right: expected)",
                               "core.i64.lt(left: next_total, right: expected)")
        self.assertNotEqual(wrong, source)
        receipt = make_receipt(parse_text(wrong), "main")
        self.assertEqual(receipt["contracts"]["outcome"], "violated")


if __name__ == "__main__":
    unittest.main()
