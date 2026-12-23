import unittest
from pathlib import Path

from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

SOURCE = (Path(__file__).resolve().parent.parent / "examples" / "nicomachus.nova").read_text(encoding="utf-8")


class Nicomachus(unittest.TestCase):
    def test_holds_and_replays(self):
        receipt = make_receipt(parse_text(SOURCE), "main")
        self.assertEqual(receipt["contracts"]["outcome"], "holds")
        self.assertEqual(verify_receipt(receipt), [])

    def test_a_wrong_identity_is_refuted(self):
        wrong = SOURCE.replace("core.i64.eq(left: next_cubes, right: square)",
                               "core.i64.eq(left: next_cubes, right: next_sum)")
        self.assertNotEqual(wrong, SOURCE)
        self.assertEqual(make_receipt(parse_text(wrong), "main")["contracts"]["outcome"], "violated")
