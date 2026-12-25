"""Prototype-sensitive graph keys must remain ordinary receipt data in JavaScript."""
import copy
import unittest

from nova.receipt import digest, make_receipt, verify_receipt
from nova.text import parse_text

from test_browser_verifier import NODE, run_js


OUTPUT_SOURCE = """module proto_output
graph main {
  n: i32 = const 7
  out __proto__ = n
}
"""

ENSURE_SOURCE = """module proto_ensure
graph main {
  __proto__: bool = const true
  ensure __proto__
  out value = __proto__
}
"""


@unittest.skipUnless(NODE, "node is not installed")
class BrowserPrototypeKeyTests(unittest.TestCase):
    def test_proto_output_name_is_preserved_and_forged_empty_result_is_rejected(self):
        receipt = make_receipt(parse_text(OUTPUT_SOURCE))
        self.assertEqual(receipt["result"], {"__proto__": 7})
        self.assertEqual(verify_receipt(receipt), [])

        forged = copy.deepcopy(receipt)
        forged["result"] = {}
        forged["digests"]["result"] = digest(forged["result"])
        self.assertTrue(verify_receipt(forged))

        self.assertEqual(
            run_js({"valid": receipt, "forged": forged}),
            {"valid": "verified", "forged": "failed"},
        )

    def test_proto_ensure_node_is_preserved_in_contract_verdicts(self):
        receipt = make_receipt(parse_text(ENSURE_SOURCE))
        self.assertEqual(receipt["contracts"]["verdicts"], {"__proto__": True})
        self.assertEqual(verify_receipt(receipt), [])

        forged = copy.deepcopy(receipt)
        forged["contracts"]["verdicts"] = {}
        forged["digests"]["contracts"] = digest(forged["contracts"])
        self.assertTrue(verify_receipt(forged))

        self.assertEqual(
            run_js({"valid": receipt, "forged": forged}),
            {"valid": "verified", "forged": "failed"},
        )


if __name__ == "__main__":
    unittest.main()
