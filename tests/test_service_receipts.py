import json
import unittest

from nova import services as sv
from nova.core import NovaError, load_module, validate_module
from nova.text import parse_text
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt

TEXT = """
graph main {
  capability clk: Clock.Read
  capability rng: Random.Read
  t: u64 = core.clock.now_ms() using clk
  r: u64 = core.random.u64() using rng
  out time = t
  out value = r
}
"""
GRAPH = parse_text(TEXT)


def providers(now=1000, seed=7):
    return {"clk": sv.FixedClock(now), "rng": sv.SeededRandom(seed)}


class ServiceReceiptTests(unittest.TestCase):
    def test_deterministic_on_both_backends(self):
        first = sv.run_with_providers(GRAPH, providers())
        compiled = sv.run_with_providers(GRAPH, providers(), execute=execute_module_compiled)
        self.assertEqual(first, compiled)
        self.assertEqual(first["outputs"]["time"], 1000)
        self.assertEqual(first, sv.run_with_providers(GRAPH, providers()))

    def test_receipt_records_providers_and_replays(self):
        receipt = sv.make_provided_receipt(GRAPH, providers())
        self.assertEqual([p["provider"] for p in receipt["providers"]], ["fixed-clock", "seeded-random"])
        self.assertEqual(sv.verify_provided_receipt(receipt, providers()), [])
        self.assertTrue(sv.verify_provided_receipt(receipt, providers(seed=8)))
        self.assertTrue(sv.verify_provided_receipt(receipt, providers(now=1001)))
        tampered = json.loads(json.dumps(receipt))
        tampered["outputs"]["time"] = 5
        self.assertTrue(sv.verify_provided_receipt(tampered, providers()))
        self.assertTrue(sv.verify_provided_receipt({"format": "x"}, providers()))

    def test_undeclared_service_is_rejected_by_the_validator(self):
        broken = json.loads(json.dumps(GRAPH))
        del broken["graphs"][0]["capabilities"]["clk"]
        with self.assertRaises(NovaError):
            validate_module(load_module(broken))

    def test_missing_provider_and_plain_receipt_fail_closed(self):
        with self.assertRaises(NovaError):
            sv.run_with_providers(GRAPH, {"clk": sv.FixedClock(1)})
        with self.assertRaises(NovaError):
            make_receipt(GRAPH)

    def test_existing_receipts_still_verify(self):
        pure = parse_text("graph main {\n  input x: i32\n  out x = x\n}\n")
        self.assertEqual(verify_receipt(make_receipt(pure, inputs={"x": 1})), [])


if __name__ == "__main__":
    unittest.main()
