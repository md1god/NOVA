import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tools"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from nova import native, wasm
from nova.catalog import (
    FEATURE_STATUS_AS_OF,
    FEATURE_STATUS_FORMAT,
    build_feature_manifest,
    collect_feature_evidence,
)
from nova.core import OPS
from generate_support_matrix import build_passports

TOOL = ROOT / "tools" / "nova_feature_manifest.py"
MANIFEST_PATH = ROOT / "docs" / "FEATURE-STATUS.json"
BASELINE_PATH = ROOT / "conformance" / "compatibility-baseline" / "v0.1-baseline.json"


class FeatureManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.passports = build_passports()
        cls.baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        cls.evidence = collect_feature_evidence(cls.passports, cls.baseline)
        cls.manifest = build_feature_manifest(cls.evidence)

    def test_checked_in_manifest_matches_generated_output(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--check"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("feature manifest is current", proc.stdout)
        on_disk = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(on_disk, self.manifest)

    def test_manifest_schema_and_feature_entries_are_well_formed(self):
        self.assertEqual(self.manifest["schema"], FEATURE_STATUS_FORMAT)
        self.assertEqual(self.manifest["as_of"], FEATURE_STATUS_AS_OF)
        self.assertEqual(self.manifest["project"], "NOVA")
        definitions = self.manifest["status_definitions"]
        features = self.manifest["features"]
        ids = [feature["id"] for feature in features]
        self.assertEqual(len(ids), len(set(ids)))
        for feature in features:
            self.assertIn(feature["status"], definitions, feature["id"])
            self.assertTrue(feature["scope"], feature["id"])
            if "executors" in feature:
                self.assertTrue(feature["executors"], feature["id"])
            for executor in feature.get("executors", []):
                self.assertIsInstance(executor, str)
                self.assertTrue(executor)

    def test_evidence_counts_come_from_live_registries_and_conformance_baseline(self):
        evidence = self.manifest["evidence"]
        self.assertEqual(evidence["generator"], "tools/nova_feature_manifest.py")
        registry = evidence["operation_registry"]
        self.assertEqual(registry["passport_format"], "nova.operation-passports/0.1")
        self.assertEqual(registry["core_operation_count"], len(OPS))
        self.assertEqual(registry["wasm_operation_count"], len(wasm.SUPPORTED_OPS))
        self.assertEqual(registry["native_c11_operation_count"], len(native.SUPPORTED_OPS))
        self.assertEqual(
            registry["supported_operation_counts"],
            self.passports["backend_operation_counts"],
        )
        self.assertEqual(registry["supported_operation_counts"]["validator"], len(OPS))
        conformance = evidence["conformance"]
        recorded = self.baseline["conformance"]
        self.assertEqual(conformance["schema"], self.baseline["schema"])
        self.assertEqual(conformance["manifest_case_count"], recorded["manifest"]["case_count"])
        for backend in ("interpreter", "python", "wasm"):
            counts = recorded["runs"][backend]["counts"]
            self.assertEqual(
                conformance["runs"][backend],
                {key: counts[key] for key in ("total", "passed", "unsupported", "failed")},
            )

    def test_generator_writes_identical_manifest_and_check_detects_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "FEATURE-STATUS.json"
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--path", str(path)],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertTrue(path.exists())
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                MANIFEST_PATH.read_text(encoding="utf-8"),
            )
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--check", "--path", str(path)],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--check", "--path", str(path)],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("stale generated feature manifest", proc.stderr)

    def test_evidence_validation_rejects_malformed_or_inconsistent_inputs(self):
        with self.assertRaises(ValueError):
            collect_feature_evidence({"format": "wrong"}, self.baseline)

        bad_counts = json.loads(json.dumps(self.passports))
        bad_counts["backend_operation_counts"]["browser"] += 1
        with self.assertRaises(ValueError):
            collect_feature_evidence(bad_counts, self.baseline)

        bad_run = json.loads(json.dumps(self.baseline))
        bad_run["conformance"]["runs"]["wasm"]["counts"]["passed"] += 1
        with self.assertRaises(ValueError):
            collect_feature_evidence(self.passports, bad_run)

        bad_manifest = json.loads(json.dumps(self.baseline))
        bad_manifest["conformance"]["manifest"]["case_count"] += 1
        with self.assertRaises(ValueError):
            collect_feature_evidence(self.passports, bad_manifest)

        failed = json.loads(json.dumps(self.baseline))
        failure_counts = failed["conformance"]["runs"]["wasm"]["counts"]
        failure_counts["failed"] += failure_counts["passed"]
        failure_counts["passed"] = 0
        with self.assertRaises(ValueError):
            collect_feature_evidence(self.passports, failed)

    def test_build_returns_defensive_copies(self):
        first = build_feature_manifest(self.evidence)
        original = first["features"][0]["status"]
        first["features"][0]["status"] = "proposed"
        first["evidence"]["operation_registry"]["core_operation_count"] = -1
        second = build_feature_manifest(self.evidence)
        self.assertEqual(second["features"][0]["status"], original)
        self.assertEqual(second["evidence"]["operation_registry"]["core_operation_count"], len(OPS))

    def test_manifest_keeps_existing_contract_assertions(self):
        features = {item["id"]: item for item in self.manifest["features"]}
        self.assertEqual(features["compiler.native-aot-bootstrap"]["status"], "partial")
        self.assertIn("wasm-backend", features["types.u64"]["executors"])
        self.assertIn("97/140 supported cases", features["compiler.wasm-backend"]["scope"])
        self.assertIn("i64/u64/f64", " ".join(features["compiler.native-aot-bootstrap"]["limits"]))


if __name__ == "__main__":
    unittest.main()
