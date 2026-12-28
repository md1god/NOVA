import unittest

from nova.receipt import make_receipt, sign_receipt, verify_receipt, verify_receipt_signature
from nova.text import parse_text

SRC = """module m
graph main {
  input x: i32
  input y: i32
  s: i32 = core.i32.add.checked(left: x, right: y)
  out sum = s
}
"""


class ReceiptSignatureS46Tests(unittest.TestCase):
    def setUp(self):
        self.module = parse_text(SRC)

    def test_optional_hmac_signature_round_trip(self):
        r = make_receipt(self.module, "main", {"x": 1, "y": 2})
        signed = sign_receipt(r, key=b"secret", key_id="k1")
        self.assertEqual(verify_receipt(r), [])  # original receipt unchanged
        self.assertEqual(verify_receipt_signature(signed, key=b"secret"), [])

    def test_wrong_key_or_tamper_fails(self):
        r = make_receipt(self.module, "main", {"x": 1, "y": 2})
        signed = sign_receipt(r, key=b"secret", key_id="k1")
        self.assertTrue(verify_receipt_signature(signed, key=b"wrong"))
        tampered = dict(signed)
        tampered["receipt"] = dict(signed["receipt"], inputs={"x": 2, "y": 2})
        self.assertTrue(verify_receipt_signature(tampered, key=b"secret"))

    def test_unsigned_or_bad_format_fails(self):
        r = make_receipt(self.module, "main", {"x": 1, "y": 2})
        self.assertTrue(verify_receipt_signature(r, key=b"secret"))


if __name__ == "__main__":
    unittest.main()
