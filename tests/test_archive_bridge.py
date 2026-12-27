import copy
import hashlib
import json
import math
import tracemalloc
import unittest
from pathlib import Path

from nova.archive import _check_f64_array_source, _result_path_tokens, execute_archive_graph, receipt_to_archive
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
        execution = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        receipt = execution["receipt"]
        self.assertEqual(receipt["result"]["total"], math.fsum([0.12, -3.0, 1e-7]))
        self.assertEqual(execution["source"]["recordId"], NUMERIC_RECORD)
        self.assertEqual(execution["source"]["archiveSha256"], hashlib.sha256(ARCHIVE).hexdigest())
        self.assertEqual(verify_receipt(receipt), [])

    def test_scalar_text_binding_is_explicit_and_not_interpreted(self):
        module = parse_text("""module archive_text
graph main {
 input prompt: str
 out prompt = prompt
}
""")
        execution = execute_archive_graph(
            ARCHIVE, module, TEXT_RECORD,
            {"prompt": {"path": ["raw", "prompt"]}},
        )
        self.assertEqual(execution["receipt"]["result"]["prompt"], "اختبار محايد")
        self.assertEqual(verify_receipt(execution["receipt"]), [])

    def test_receipt_exports_as_obs_analysis_record_and_round_trips(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        execution = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        receipt = execution["receipt"]
        exported = receipt_to_archive(ARCHIVE, execution, "Verified NOVA receipt",
                                      "2026-12-25T18:00:00Z")
        archive = read_archive(exported)
        self.assertEqual(archive["recordCount"], 3)
        self.assertFalse(archive["compatibility"]["novaCoreGraph"])
        record = archive["observations"][-1]
        self.assertEqual(record["kind"], "nova-execution-receipt")
        self.assertEqual(record["analysis"]["receipt"], receipt)
        self.assertEqual(record["analysis"]["archiveBinding"], execution["source"])
        self.assertEqual(record["provenance"]["receiptDigest"], digest(receipt))
        self.assertEqual(record["provenance"]["executionDigest"], execution["digest"])
        self.assertEqual(read_archive(exported), archive)
        with self.assertRaises(NovaError):
            receipt_to_archive(exported, execution, "Duplicate", "2026-12-25T18:01:00Z")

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

    def test_rejects_lossy_integer_to_f64_scalar_and_array_bindings(self):
        source = json.loads(ARCHIVE.decode("utf-8"))
        record = next(item for item in source["observations"] if item["id"] == NUMERIC_RECORD)
        record["raw"]["huge"] = 9007199254740993
        record["raw"]["samples"] = [9007199254740993]
        modified = json.dumps(source, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        scalar_module = parse_text("""module archive_f64_scalar
graph main {
 input value: f64
 out value = value
}
""")
        with self.assertRaises(NovaError):
            execute_archive_graph(modified, scalar_module, NUMERIC_RECORD,
                                  {"value": {"path": ["raw", "huge"]}})
        array_module = parse_text("""module archive_f64_array
graph main {
 input values: f64[]
 out values = values
}
""")
        with self.assertRaises(NovaError):
            execute_archive_graph(modified, array_module, NUMERIC_RECORD,
                                  {"values": {"path": ["raw", "samples"], "shape": [1]}})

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
        execution = execute_archive_graph(
            ARCHIVE, valid_module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        tampered = copy.deepcopy(execution)
        tampered["receipt"]["result"]["total"] += 1.0
        with self.assertRaises(NovaError):
            receipt_to_archive(ARCHIVE, tampered, "Tampered", "2026-12-25T18:02:00Z")
        tampered_source = copy.deepcopy(execution)
        tampered_source["source"]["bindings"]["samples"]["path"] = ["raw", "prompt"]
        tampered_source["digest"] = digest({
            "receipt": tampered_source["receipt"], "source": tampered_source["source"]
        })
        with self.assertRaises(NovaError):
            receipt_to_archive(ARCHIVE, tampered_source, "Forged source", "2026-12-25T18:03:00Z")


    def test_archive_only_replay_reproduces_receipt_and_execution_digest(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        execution = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        exported = receipt_to_archive(ARCHIVE, execution, "Replayable receipt",
                                      "2026-12-25T18:10:00Z")
        archived = read_archive(exported)["observations"][-1]
        from nova.archive import replay_archive_execution
        replayed = replay_archive_execution(exported, archived["id"])
        self.assertEqual(replayed["receipt"], execution["receipt"])
        self.assertEqual(replayed["source"], execution["source"])
        self.assertEqual(replayed["digest"], execution["digest"])

    def test_archive_only_replay_fails_closed_on_tampered_digest(self):
        from nova.archive import replay_archive_execution
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        execution = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        exported = receipt_to_archive(ARCHIVE, execution, "Replayable receipt",
                                      "2026-12-25T18:11:00Z")
        damaged = json.loads(exported.decode("utf-8"))
        damaged["observations"][-1]["provenance"]["receiptDigest"] = "0" * 64
        encoded = json.dumps(damaged, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with self.assertRaises(NovaError):
            replay_archive_execution(encoded, damaged["observations"][-1]["id"])

    def test_archive_only_replay_fails_closed_on_missing_binding_field(self):
        from nova.archive import replay_archive_execution
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        execution = execute_archive_graph(
            ARCHIVE, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        exported = receipt_to_archive(ARCHIVE, execution, "Replayable receipt",
                                      "2026-12-25T18:12:00Z")
        damaged = json.loads(exported.decode("utf-8"))
        del damaged["observations"][-1]["analysis"]["archiveBinding"]["bindings"]["samples"]
        encoded = json.dumps(damaged, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with self.assertRaises(NovaError):
            replay_archive_execution(encoded, damaged["observations"][-1]["id"])


    def test_archive_binding_rejects_oversized_string_path_tokens(self):
        source = json.loads(ARCHIVE.decode("utf-8"))
        record = next(item for item in source["observations"] if item["id"] == NUMERIC_RECORD)
        oversized_key = "x" * 257
        record["raw"][oversized_key] = "value behind an oversized path token"
        data = json.dumps(source, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        module = parse_text("""module archive_text
graph main {
 input value: str
 out value = value
}
""")
        with self.assertRaises(NovaError):
            execute_archive_graph(
                data, module, NUMERIC_RECORD, {"value": {"path": ["raw", oversized_key]}}
            )
        with self.assertRaises(NovaError):
            _result_path_tokens([oversized_key], "finding path")

    def test_f64_array_source_walk_has_width_bounded_temporary_memory(self):
        values = [0.25] * 20_000
        tracemalloc.start()
        try:
            _check_f64_array_source(values, "binding samples")
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 512 * 1024)

    def test_f64_array_source_preserves_nested_value_error_location(self):
        with self.assertRaisesRegex(
            NovaError, r"binding samples\\[1\\]\\[0\\]: expected finite f64\\."
        ):
            _check_f64_array_source([0.25, [True]], "binding samples")


if __name__ == "__main__":
    unittest.main()
