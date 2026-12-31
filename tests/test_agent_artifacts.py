import hashlib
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

from nova.agent_artifacts import (
    ARTIFACT_FORMAT,
    ARTIFACT_KINDS,
    ARTIFACT_REPORT_FORMAT,
    MAX_ARTIFACT_BYTES,
    artifact_digest,
    artifact_payload_fields,
    artifact_report,
    artifact_schema,
    artifact_summary,
    decode_artifact,
    encode_artifact,
    make_artifact,
    validate_artifact,
)
from nova.agent_protocol import canonical_json_bytes
from nova.errors import ErrorCode, NovaError

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
DIGEST_C = "c" * 64
PRODUCER = {"name": "nova-test", "version": "0.1.0"}


def sample_payload(kind):
    return {
        "task": {
            "title": "Close task",
            "status": "open",
            "acceptanceCriteria": ["tests pass"],
            "owns": ["src/nova/agent_artifacts.py"],
            "dependsOn": ["U14-1"],
        },
        "source": {
            "path": "src/nova/agent_artifacts.py",
            "language": "python",
            "contentDigest": DIGEST_A,
            "byteLength": 1234,
        },
        "core": {
            "graphFormat": "nova.graph/0.1",
            "moduleDigest": DIGEST_A,
            "graphs": ["main"],
            "operations": ["core.i32.add"],
        },
        "plan": {
            "steps": [
                {"id": "step-1", "action": "inspect", "target": "src/nova/agent_artifacts.py"},
                {"id": "step-2", "action": "test", "target": "tests/test_agent_artifacts.py"},
            ]
        },
        "patch": {
            "baseDigest": DIGEST_A,
            "entries": [
                {
                    "path": "src/nova/agent_artifacts.py",
                    "change": "modified",
                    "beforeDigest": DIGEST_B,
                    "afterDigest": DIGEST_C,
                    "diff": "--- a\n+++ b\n",
                }
            ],
        },
        "diagnostics": {
            "diagnostics": [
                {
                    "severity": "error",
                    "code": "nova.validation.invalid_input",
                    "message": "bad input",
                    "path": "src/nova/x.py",
                    "line": 3,
                    "column": 1,
                }
            ]
        },
        "tests": {
            "command": ["python3", "-m", "unittest"],
            "status": "passed",
            "counts": {"total": 4, "passed": 4, "failed": 0, "skipped": 0, "unsupported": 0},
            "logDigest": DIGEST_A,
        },
        "receipt": {
            "receiptFormat": "nova.receipt/0.3",
            "receiptDigest": DIGEST_A,
            "summary": "replayed",
        },
        "proof": {
            "proofFormat": "nova.proof-artifact/0.1",
            "proofDigest": DIGEST_A,
            "formalStatus": "incomplete",
        },
    }[kind]


class ArtifactRoundTripTests(unittest.TestCase):
    def test_every_kind_round_trips_with_canonical_digest(self):
        self.assertEqual(len(ARTIFACT_KINDS), 9)
        for kind in ARTIFACT_KINDS:
            artifact = make_artifact(kind, f"artifact-{kind}", sample_payload(kind), producer=PRODUCER)
            self.assertEqual(artifact["format"], ARTIFACT_FORMAT)
            self.assertEqual(artifact["kind"], kind)
            self.assertEqual(set(artifact), {"format", "kind", "artifactId", "producer", "payload", "digest"})
            body = {key: artifact[key] for key in ("format", "kind", "artifactId", "producer", "payload")}
            expected = hashlib.sha256(canonical_json_bytes(body)).hexdigest()
            self.assertEqual(artifact["digest"], expected)
            self.assertEqual(artifact_digest(artifact), expected)
            self.assertEqual(validate_artifact(artifact), artifact)
            encoded = encode_artifact(artifact)
            self.assertEqual(decode_artifact(encoded), artifact)
            self.assertEqual(decode_artifact(encoded.decode("utf-8")), artifact)
            report = artifact_report(artifact)
            self.assertEqual(report["format"], ARTIFACT_REPORT_FORMAT)
            self.assertTrue(report["digestValid"])
            self.assertTrue(report["payloadValid"])
            self.assertFalse(report["authenticated"])
            self.assertFalse(report["formalProof"])

    def test_tampering_payload_or_digest_fails_closed(self):
        artifact = make_artifact("task", "t1", sample_payload("task"), producer=PRODUCER)
        tampered = json.loads(json.dumps(artifact))
        tampered["payload"]["status"] = "complete"
        with self.assertRaises(NovaError) as ctx:
            validate_artifact(tampered)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertIn("digest", ctx.exception.message)
        wrong = json.loads(json.dumps(artifact))
        wrong["digest"] = "0" * 64
        with self.assertRaises(NovaError):
            validate_artifact(wrong)
        malformed = json.loads(json.dumps(artifact))
        malformed["digest"] = "not-a-digest"
        with self.assertRaises(NovaError):
            validate_artifact(malformed)

    def test_unknown_fields_and_bad_envelope_inputs_fail_closed(self):
        artifact = make_artifact("source", "s1", sample_payload("source"), producer=PRODUCER)
        extra = json.loads(json.dumps(artifact))
        extra["extra"] = 1
        with self.assertRaises(NovaError):
            validate_artifact(extra)
        missing = json.loads(json.dumps(artifact))
        del missing["digest"]
        with self.assertRaises(NovaError):
            validate_artifact(missing)
        bad_payload = json.loads(json.dumps(artifact))
        bad_payload["payload"]["extra"] = 1
        with self.assertRaises(NovaError):
            validate_artifact(bad_payload)
        for bad in (None, [], "artifact", 3):
            with self.assertRaises(NovaError):
                validate_artifact(bad)
        wrong_format = json.loads(json.dumps(artifact))
        wrong_format["format"] = "nova.agent-artifact/9.9"
        with self.assertRaises(NovaError):
            validate_artifact(wrong_format)
        unknown_kind = json.loads(json.dumps(artifact))
        unknown_kind["kind"] = "unknown"
        with self.assertRaises(NovaError):
            validate_artifact(unknown_kind)
        bad_id = json.loads(json.dumps(artifact))
        bad_id["artifactId"] = "../bad"
        with self.assertRaises(NovaError):
            validate_artifact(bad_id)
        bad_producer = json.loads(json.dumps(artifact))
        bad_producer["producer"] = {"name": "x", "version": "1", "extra": "y"}
        with self.assertRaises(NovaError):
            validate_artifact(bad_producer)

    def test_defensive_copies_and_make_validation(self):
        payload = sample_payload("task")
        artifact = make_artifact("task", "t1", payload, producer=PRODUCER)
        payload["title"] = "mutated"
        artifact["payload"]["title"] = "mutated"
        revalidated = validate_artifact(make_artifact("task", "t1", sample_payload("task"), producer=PRODUCER))
        self.assertEqual(revalidated["payload"]["title"], "Close task")
        with self.assertRaises(NovaError):
            make_artifact("unknown", "x", {})
        with self.assertRaises(NovaError):
            make_artifact("task", "bad id!", sample_payload("task"), producer=PRODUCER)
        with self.assertRaises(NovaError):
            make_artifact("task", "t1", sample_payload("task"), producer={"name": "bad name", "version": "1"})

    def test_decode_rejects_duplicate_keys_nonfinite_and_oversize(self):
        artifact = make_artifact("receipt", "r1", sample_payload("receipt"), producer=PRODUCER)
        raw = encode_artifact(artifact).decode("utf-8")
        duplicate = raw.replace('"kind":"receipt"', '"kind":"receipt","kind":"receipt"', 1)
        with self.assertRaises(NovaError):
            decode_artifact(duplicate)
        bad_json = raw.replace('"byteLength"', '"byteLength"')  # untouched control
        self.assertEqual(decode_artifact(bad_json)["artifactId"], "r1")
        with self.assertRaises(NovaError):
            decode_artifact(b"{" + b" " * (MAX_ARTIFACT_BYTES + 1) + b"}")
        with self.assertRaises(NovaError):
            decode_artifact(b"\xff\xfe")
        with self.assertRaises(NovaError):
            decode_artifact(b"{not json}")
        with self.assertRaises(NovaError):
            decode_artifact([1, 2])
        tests_artifact = make_artifact("tests", "t1", sample_payload("tests"), producer=PRODUCER)
        nan_payload = json.dumps(tests_artifact).replace('"total": 4', '"total": NaN', 1)
        with self.assertRaises(NovaError):
            decode_artifact(nan_payload)


class PayloadValidationTests(unittest.TestCase):
    def assert_payload_rejected(self, kind, payload):
        with self.assertRaises(NovaError):
            make_artifact(kind, f"bad-{kind}", payload, producer=PRODUCER)

    def test_task_payload_rules(self):
        base = sample_payload("task")
        bad = json.loads(json.dumps(base)); bad["status"] = "done"
        self.assert_payload_rejected("task", bad)
        bad = json.loads(json.dumps(base)); bad["title"] = ""
        self.assert_payload_rejected("task", bad)
        bad = json.loads(json.dumps(base)); bad["acceptanceCriteria"] = []
        self.assert_payload_rejected("task", bad)
        bad = json.loads(json.dumps(base)); bad["owns"] = ["../escape"]
        self.assert_payload_rejected("task", bad)
        bad = json.loads(json.dumps(base)); bad["owns"] = ["a/b", "a/b"]
        self.assert_payload_rejected("task", bad)
        bad = json.loads(json.dumps(base)); bad["dependsOn"] = ["U1", "U1"]
        self.assert_payload_rejected("task", bad)

    def test_source_and_core_payload_rules(self):
        bad = sample_payload("source"); bad["path"] = "/etc/passwd"
        self.assert_payload_rejected("source", bad)
        bad = sample_payload("source"); bad["path"] = "a/../b"
        self.assert_payload_rejected("source", bad)
        bad = sample_payload("source"); bad["contentDigest"] = "A" * 64
        self.assert_payload_rejected("source", bad)
        bad = sample_payload("source"); bad["byteLength"] = True
        self.assert_payload_rejected("source", bad)
        bad = sample_payload("core"); bad["graphFormat"] = "nova.graph/9.9"
        self.assert_payload_rejected("core", bad)
        bad = sample_payload("core"); bad["graphs"] = ["main", "main"]
        self.assert_payload_rejected("core", bad)

    def test_plan_and_patch_payload_rules(self):
        bad = sample_payload("plan"); bad["steps"] = []
        self.assert_payload_rejected("plan", bad)
        bad = sample_payload("plan"); bad["steps"][1]["id"] = "step-1"
        self.assert_payload_rejected("plan", bad)
        bad = sample_payload("patch"); bad["entries"][0]["beforeDigest"] = bad["entries"][0]["afterDigest"]
        self.assert_payload_rejected("patch", bad)
        bad = sample_payload("patch"); bad["entries"][0]["change"] = "added"
        self.assert_payload_rejected("patch", bad)
        bad = sample_payload("patch"); bad["entries"][0]["change"] = "deleted"
        self.assert_payload_rejected("patch", bad)
        bad = sample_payload("patch"); bad["entries"].append(json.loads(json.dumps(bad["entries"][0])))
        bad["entries"][1]["change"] = "added"
        bad["entries"][1].pop("beforeDigest")
        self.assert_payload_rejected("patch", bad)
        good_add = sample_payload("patch")
        entry = good_add["entries"][0]
        entry["change"] = "added"; entry.pop("beforeDigest")
        make_artifact("patch", "patch-add", good_add, producer=PRODUCER)

    def test_diagnostics_and_tests_payload_rules(self):
        bad = sample_payload("diagnostics"); bad["diagnostics"][0]["severity"] = "fatal"
        self.assert_payload_rejected("diagnostics", bad)
        bad = sample_payload("diagnostics"); bad["diagnostics"][0]["line"] = 0
        self.assert_payload_rejected("diagnostics", bad)
        bad = sample_payload("diagnostics"); bad["diagnostics"][0]["column"] = True
        self.assert_payload_rejected("diagnostics", bad)
        bad = sample_payload("tests"); bad["counts"]["total"] = 5
        self.assert_payload_rejected("tests", bad)
        bad = sample_payload("tests"); bad["status"] = "passed"; bad["counts"]["failed"] = 1; bad["counts"]["passed"] = 3
        self.assert_payload_rejected("tests", bad)
        bad = sample_payload("tests"); bad["status"] = "failed"
        self.assert_payload_rejected("tests", bad)
        bad = sample_payload("tests"); bad["command"] = []
        self.assert_payload_rejected("tests", bad)

    def test_receipt_and_proof_payload_rules(self):
        bad = sample_payload("receipt"); bad["receiptFormat"] = "nova.receipt/9.9"
        self.assert_payload_rejected("receipt", bad)
        bad = sample_payload("receipt"); bad["receiptDigest"] = "xyz"
        self.assert_payload_rejected("receipt", bad)
        bad = sample_payload("proof"); bad["formalStatus"] = "proved"
        self.assert_payload_rejected("proof", bad)
        bad = sample_payload("proof"); bad["proofFormat"] = "other"
        self.assert_payload_rejected("proof", bad)

    def test_summary_and_metadata_helpers(self):
        summary = artifact_summary()
        self.assertEqual(summary["format"], ARTIFACT_FORMAT)
        self.assertEqual([item["kind"] for item in summary["kinds"]], list(ARTIFACT_KINDS))
        self.assertEqual(summary["limits"]["max_bytes"], MAX_ARTIFACT_BYTES)
        self.assertIn("not authentication", " ".join(summary["non_claims"]))
        fields = artifact_payload_fields("task")
        self.assertEqual(fields["required"], ["title", "status", "acceptanceCriteria"])
        fields["properties"].clear()
        self.assertIn("title", artifact_payload_fields("task")["properties"])
        with self.assertRaises(NovaError):
            artifact_payload_fields("unknown")
        with self.assertRaises(NovaError):
            artifact_schema("unknown")


class SchemaCoverageTests(unittest.TestCase):
    def test_checked_in_schemas_match_generated_schemas_for_all_kinds(self):
        schemas_dir = ROOT / "schemas" / "agent"
        expected_files = {
            f"agent-artifact-{kind}-0.1.schema.json" for kind in ARTIFACT_KINDS
        }
        actual_files = {
            path.name for path in schemas_dir.glob("agent-artifact-*.schema.json")
        }
        self.assertEqual(actual_files, expected_files)
        for kind in ARTIFACT_KINDS:
            path = schemas_dir / f"agent-artifact-{kind}-0.1.schema.json"
            checked_in = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(checked_in, artifact_schema(kind), kind)
            self.assertEqual(checked_in["properties"]["kind"]["const"], kind)
            self.assertFalse(checked_in["additionalProperties"])
            self.assertEqual(
                checked_in["properties"]["payload"]["required"],
                artifact_payload_fields(kind)["required"],
            )
            self.assertEqual(
                checked_in["properties"]["payload"]["additionalProperties"], False
            )
            for required in ("format", "kind", "artifactId", "producer", "payload", "digest"):
                self.assertIn(required, checked_in["required"])

    def test_schema_generator_check_mode_detects_drift(self):
        tool = ROOT / "tools" / "generate_agent_artifact_schemas.py"
        self.assertTrue(tool.exists())
        proc = subprocess.run(
            [sys.executable, str(tool), "--check"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("agent artifact schemas are current", proc.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(tool), "--out", tmp],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            generated = sorted(path.name for path in Path(tmp).glob("*.json"))
            self.assertEqual(generated, sorted(
                f"agent-artifact-{kind}-0.1.schema.json" for kind in ARTIFACT_KINDS
            ))

    def test_cli_generator_leaves_non_artifact_schemas_untouched(self):
        schemas_dir = ROOT / "schemas" / "agent"
        baseline = {
            path.name: path.read_text(encoding="utf-8")
            for path in schemas_dir.glob("*.json")
            if not path.name.startswith("agent-artifact-")
        }
        self.assertIn("agent-envelope-0.1.schema.json", baseline)
        tool = ROOT / "tools" / "generate_agent_artifact_schemas.py"
        proc = subprocess.run(
            [sys.executable, str(tool), "--check"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        current = {
            path.name: path.read_text(encoding="utf-8")
            for path in schemas_dir.glob("*.json")
            if not path.name.startswith("agent-artifact-")
        }
        self.assertEqual(current, baseline)


if __name__ == "__main__":
    unittest.main()
