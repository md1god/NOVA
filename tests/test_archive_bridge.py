import copy
import math
import unittest
from pathlib import Path

from nova.archive import execute_archive_graph, receipt_to_archive
from nova.errors import NovaError
from nova.obs import read_archive
from nova.receipt import digest, verify_receipt
from nova.text import parse_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "explorer-archive.json"
ARCHIVE = FIXTURE.read_bytes()
NUMERIC_RECORD = "nova-observation-9b4a4cb1-f0f7-4a02-91fe-035c687d56a2"
TEXT_RECORD = "nova-observation-87f72ff4-8d1c-4614-9cdd-c02be81fd7ad"


class ArchiveGraphBridgeTests(unittest.TestCase):
    def test_explicit_numeric_binding_creates_reproducible_receipt(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        receipt = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        self.assertEqual(receipt["result"]["total"], math.fsum([0.12, -3.0, 1e-7]))
        self.assertEqual(verify_receipt(receipt), [])

    def test_scalar_text_binding_is_explicit_and_not_interpreted(self):
        module = parse_text("""module archive_text
graph main {
 input prompt: str
 out prompt = prompt
}
""")
        receipt = execute_archive_graph(
            ARCHIVE, module, TEXT_RECORD,
            {"prompt": {"path": ["raw", "prompt"]}},
        )
        self.assertEqual(receipt["result"]["prompt"], "اختبار محايد")
        self.assertEqual(verify_receipt(receipt), [])

    def test_receipt_exports_as_obs_analysis_record_and_round_trips(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        receipt = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        exported = receipt_to_archive(ARCHIVE, receipt, "Verified NOVA receipt",
                                      "2026-12-25T18:00:00Z")
        archive = read_archive(exported)
        self.assertEqual(archive["recordCount"], 3)
        self.assertFalse(archive["compatibility"]["novaCoreGraph"])
        record = archive["observations"][-1]
        self.assertEqual(record["kind"], "nova-execution-receipt")
        self.assertEqual(record["analysis"]["receipt"], receipt)
        self.assertEqual(record["provenance"]["receiptDigest"], digest(receipt))
        self.assertEqual(read_archive(exported), archive)
        with self.assertRaises(NovaError):
            receipt_to_archive(exported, receipt, "Duplicate", "2026-12-25T18:01:00Z")

    def test_archive_api_requires_bytes(self):
        with self.assertRaises(NovaError):
            execute_archive_graph("not bytes", {}, NUMERIC_RECORD, {})
        with self.assertRaises(NovaError):
            receipt_to_archive("not bytes", {}, "title", "2026-12-25T18:00:00Z")

    def test_rejects_bad_paths_shapes_and_binding_sets(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        bad_bindings = [
            {"samples": {"path": ["analysis", "prompt"], "shape": [3]}},
            {"samples": {"path": ["raw", "samples"], "shape": [2]}},
            {"samples": {"path": ["raw", "__proto__"], "shape": [3]}},
            {},
            {"samples": {"path": ["raw", "samples"], "shape": [3], "unit": "V"}},
        ]
        for bindings in bad_bindings:
            with self.subTest(bindings=bindings), self.assertRaises(NovaError):
                execute_archive_graph(ARCHIVE, module, NUMERIC_RECORD, bindings)

    def test_rejects_wrong_scalar_type_and_tampered_receipt_export(self):
        module = parse_text("""module archive_int
graph main {
 input count: i32
 out count = count
}
""")
        with self.assertRaises(NovaError):
            execute_archive_graph(ARCHIVE, module, NUMERIC_RECORD,
                                  {"count": {"path": ["raw", "samples", 0]}})
        valid_module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        receipt = execute_archive_graph(
            ARCHIVE, valid_module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        tampered = copy.deepcopy(receipt)
        tampered["result"]["total"] += 1.0
        with self.assertRaises(NovaError):
            receipt_to_archive(ARCHIVE, tampered, "Tampered", "2026-12-25T18:02:00Z")


if __name__ == "__main__":
    unittest.main()
