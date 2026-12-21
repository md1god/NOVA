import copy
import unittest

from nova.core import NovaError
from nova.receipt import canonical, make_receipt, verify_receipt
from nova.text import parse_text

SRC = """module m
graph main {
  input x: i32
  input y: i32
  s: i32 = core.i32.add.checked(left: x, right: y)
  out sum = s
}
"""


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.module = parse_text(SRC)
        self.receipt = make_receipt(self.module, inputs={"x": 40, "y": 2})

    def test_roundtrip_verifies(self):
        self.assertEqual(self.receipt["result"], {"sum": 42})
        self.assertEqual(verify_receipt(self.receipt), [])

    def test_deterministic_digests(self):
        again = make_receipt(self.module, inputs={"y": 2, "x": 40})
        self.assertEqual(self.receipt["digests"], again["digests"])

    def test_tampered_result_rejected(self):
        bad = copy.deepcopy(self.receipt)
        bad["result"]["sum"] = 43
        self.assertTrue(verify_receipt(bad))

    def test_tampered_result_with_fixed_digest_still_rejected(self):
        from nova.receipt import digest
        bad = copy.deepcopy(self.receipt)
        bad["result"]["sum"] = 43
        bad["digests"]["result"] = digest(bad["result"])
        self.assertTrue(any("reproduce" in p for p in verify_receipt(bad)))

    def test_tampered_input_rejected(self):
        bad = copy.deepcopy(self.receipt)
        bad["inputs"]["x"] = 41
        self.assertTrue(verify_receipt(bad))

    def test_garbage_receipts_do_not_crash(self):
        for junk in (None, 5, [], {}, {"format": "nova.receipt/0.1"},
                     {**self.receipt, "digests": 3}, {**self.receipt, "module": 7}):
            self.assertTrue(verify_receipt(junk))

    def test_overflow_input_fails_closed(self):
        with self.assertRaises(NovaError):
            make_receipt(self.module, inputs={"x": 2**31 - 1, "y": 1})

    def test_canonical_rejects_nan(self):
        with self.assertRaises(NovaError):
            canonical({"a": float("nan")})


if __name__ == "__main__":
    unittest.main()
