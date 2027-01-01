"""Strict Explorer NOVA-OBS archive reader and round-trip conformance (U11-5)."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from nova import archive as archive_bridge
from nova import obs
from nova.errors import NovaError
from nova.obs import MAX_DEPTH, read_archive, round_trip_archive, serialize_archive
from nova.text import parse_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "explorer-archive.json"
NUMERIC_RECORD = "nova-observation-9b4a4cb1-f0f7-4a02-91fe-035c687d56a2"


class ExplorerArchiveRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.data = FIXTURE.read_bytes()
        self.expected = json.loads(self.data)
        self.archive = read_archive(self.data)

    def test_fixture_round_trip_is_value_preserving_and_stable(self):
        self.assertEqual(self.archive, self.expected)
        pretty = round_trip_archive(self.data)
        self.assertEqual(pretty, serialize_archive(self.expected, indent=2))
        self.assertEqual(read_archive(pretty), self.archive)
        self.assertTrue(pretty.endswith(b"\n"))
        self.assertEqual(round_trip_archive(pretty), pretty)

        compact = round_trip_archive(self.data, indent=None)
        self.assertEqual(compact, serialize_archive(self.archive, indent=None))
        self.assertFalse(compact.endswith(b"\n"))
        self.assertIn(b'"format":"NOVA-OBS-ARCHIVE/0.1"', compact)
        self.assertEqual(read_archive(compact), self.archive)
        self.assertEqual(round_trip_archive(compact, indent=None), compact)
        self.assertEqual(json.loads(pretty), self.expected)

    def test_numeric_types_and_unicode_survive_round_trip(self):
        archive = copy.deepcopy(self.expected)
        archive["observations"][1]["raw"] = {
            "int": 0,
            "negative_int": -3,
            "float": 1.0,
            "negative_zero": -0.0,
            "small": 1e-7,
            "nested": [{"text": "عربي", "flag": True, "none": None}],
            "empty": {},
        }
        encoded = serialize_archive(archive)
        decoded = read_archive(encoded)
        raw = decoded["observations"][1]["raw"]
        self.assertIs(type(raw["int"]), int)
        self.assertIs(type(raw["float"]), float)
        self.assertEqual(raw["negative_int"], -3)
        self.assertEqual(raw["small"], 1e-7)
        self.assertLess(math.copysign(1.0, raw["negative_zero"]), 0)
        self.assertEqual(raw["nested"][0]["text"], "عربي")
        self.assertIs(raw["nested"][0]["flag"], True)
        self.assertIsNone(raw["nested"][0]["none"])
        self.assertEqual(decoded, archive)
        self.assertEqual(read_archive(round_trip_archive(encoded)), archive)

    def test_serialize_rejects_invalid_or_lossy_archives(self):
        for mutate in (
            lambda a: a["observations"][0].pop("provenance"),
            lambda a: a["observations"][0]["raw"].update({"__proto__": 1}),
            lambda a: a["observations"][0]["raw"].update({"x": float("nan")}),
            lambda a: a["observations"][0]["raw"].update({"x": float("inf")}),
            lambda a: a["observations"][0]["raw"].update({"x": (1, 2)}),
            lambda a: a["observations"][0]["raw"].update({1: "x"}),
            lambda a: a["observations"][0]["raw"].update({"huge": 10 ** 400}),
            lambda a: a["observations"][0].update({"raw": "a" * (1024 * 1024)}),
            lambda a: a["observations"][0].update({"tags": [1]}),
            lambda a: a.update({"extra": 1}),
        ):
            with self.subTest(mutation=mutate):
                archive = copy.deepcopy(self.expected)
                mutate(archive)
                with self.assertRaises(NovaError):
                    serialize_archive(archive)
        deep: object = 0
        for _ in range(MAX_DEPTH + 1):
            deep = [deep]
        archive = copy.deepcopy(self.expected)
        archive["observations"][0]["raw"] = deep
        with self.assertRaises(NovaError):
            serialize_archive(archive)
        with self.assertRaises(NovaError):
            serialize_archive([])
        for indent in (0, -1, 9, True, "2"):
            with self.assertRaises(NovaError):
                serialize_archive(self.archive, indent=indent)

    def test_round_trip_archive_rejects_malformed_bytes(self):
        bad_inputs = (
            b"", b"\xff", b'{"a":1,"a":2}', b'{"__proto__":1}',
            b'{"format":"NOVA-OBS-ARCHIVE/0.1","formatVersion":1}',
            b"[]", b"null",
        )
        for data in bad_inputs:
            with self.subTest(data=data[:24]):
                with self.assertRaises(NovaError):
                    round_trip_archive(data)
        with self.assertRaises(NovaError):
            round_trip_archive(b"{}", indent=0)

    def test_receipt_export_archive_round_trips(self):
        module = parse_text("""module archive_sum
graph main {
 input samples: f64[]
 total: f64 = core.f64a.sum(array: samples)
 out total = total
}
""")
        execution = archive_bridge.execute_archive_graph(
            self.data, module, NUMERIC_RECORD,
            {"samples": {"path": ["raw", "samples"], "shape": [3]}},
        )
        exported = archive_bridge.receipt_to_archive(
            self.data, execution, "Verified NOVA receipt", "2026-12-25T18:00:00Z",
        )
        archive = read_archive(exported)
        self.assertEqual(archive["recordCount"], 3)
        compact = round_trip_archive(exported, indent=None)
        self.assertEqual(compact, exported)
        pretty = round_trip_archive(exported)
        self.assertEqual(read_archive(pretty), archive)
        self.assertEqual(round_trip_archive(pretty), pretty)
        self.assertEqual(serialize_archive(archive, indent=None), exported)

    def test_cli_round_trip_real_path(self):
        with tempfile.TemporaryDirectory() as directory:
            td = Path(directory)
            out = td / "round-trip.json"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            env["PYTHONPATH"] = str(ROOT / "src")
            proc = subprocess.run(
                [sys.executable, "-m", "nova.obs", str(FIXTURE), "--round-trip", str(out)],
                capture_output=True, text=True, env=env, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout.strip())
            self.assertTrue(summary["valid"])
            self.assertEqual(summary["records"], 2)
            self.assertEqual(summary["roundTrip"]["output"], str(out))
            written = out.read_bytes()
            self.assertEqual(summary["roundTrip"]["sha256"], hashlib.sha256(written).hexdigest())
            self.assertEqual(read_archive(written), self.archive)
            self.assertEqual(written, round_trip_archive(self.data))

            again = td / "again.json"
            proc2 = subprocess.run(
                [sys.executable, "-m", "nova.obs", str(out), "--round-trip", str(again), "--compact"],
                capture_output=True, text=True, env=env, timeout=60,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(again.read_bytes(), round_trip_archive(self.data, indent=None))
            self.assertEqual(read_archive(again.read_bytes()), self.archive)

            invalid = td / "invalid.json"
            invalid.write_bytes(b'{"format":"wrong"}')
            rejected_out = td / "rejected.json"
            self.assertEqual(obs.main([str(invalid), "--round-trip", str(rejected_out)]), 1)
            self.assertFalse(rejected_out.exists())
            self.assertEqual(obs.main([str(FIXTURE)]), 0)

    def test_unencodable_text_fails_closed_with_a_nova_error(self):
        broken = copy.deepcopy(self.archive)
        broken["observations"][0]["label"] = "\ud800"
        for indent in (2, None):
            with self.assertRaises(NovaError):
                serialize_archive(broken, indent=indent)


if __name__ == "__main__":
    unittest.main()
