import base64
import copy
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from nova.proof_artifact import (
    PROOF_ARTIFACT_FORMAT,
    PROOF_STATUS_INCOMPLETE,
    canonical_artifact_bytes,
    proof_artifact_report,
    validate_proof_artifact,
)
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text
from nova.errors import NovaError


def payload(language, version, raw):
    return {
        "language": language,
        "version": version,
        "encoding": "base64",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "data": base64.b64encode(raw).decode("ascii"),
    }


def proof_payload(fmt, version, raw):
    return {
        "format": fmt,
        "version": version,
        "encoding": "base64",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "data": base64.b64encode(raw).decode("ascii"),
    }


def artifact():
    proposition = payload("nova.proposition", "0.1", b'{"atom":"x"}')
    assumption = {
        "id": "A1",
        "kind": "external-contract",
        "statement": payload("nova.assumption", "0.1", b'{"atom":"host_arithmetic_exact"}'),
        "source": "docs/contracts/arithmetic.md",
    }
    return {
        "format": PROOF_ARTIFACT_FORMAT,
        "claim_kind": "functional-correctness",
        "subject": {
            "module_format": "nova.graph/0.1",
            "module_sha256": "a" * 64,
            "core_semantic_version": "0.1",
            "graph": "main",
            "operations": [{"id": "core.i32.eq", "semantic_version": "1"}],
        },
        "proposition": proposition,
        "assumptions": [assumption],
        "proof": proof_payload("candidate.opaque-proof", "0.1", b"opaque-candidate-proof-bytes"),
        "producer": {"tool": "candidate-generator", "version": "0.0.1", "agent_assisted": True},
    }


class ProofArtifactEnvelopeTests(unittest.TestCase):
    def test_valid_artifact_has_integrity_report_but_remains_formally_incomplete(self):
        value = artifact()
        self.assertIs(validate_proof_artifact(value), value)
        report = proof_artifact_report(value)
        self.assertEqual(report["format"], "nova.proof-artifact-report/0.2")
        self.assertTrue(report["envelope_valid"])
        self.assertTrue(report["payload_digests_valid"])
        self.assertEqual(report["formal_status"], PROOF_STATUS_INCOMPLETE)
        self.assertEqual(report["checker"]["id"], "nova.propositional-kernel")
        self.assertEqual(report["proof_check"]["status"], "unsupported")
        self.assertIn("does not establish", report["reason"])

    def test_invalid_envelope_fields_are_rejected(self):
        for key in ("unknown", "proof_status"):
            bad = copy.deepcopy(artifact())
            bad[key] = "formally_proved"
            with self.subTest(key=key), self.assertRaises(NovaError):
                validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        del bad["assumptions"]
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)

    def test_claim_and_assumption_enums_are_closed(self):
        bad = copy.deepcopy(artifact())
        bad["claim_kind"] = "tests-passed"
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        bad["assumptions"][0]["kind"] = "trusted-by-agent"
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)

    def test_base64_and_payload_digests_are_validated(self):
        bad = copy.deepcopy(artifact())
        bad["proof"]["data"] = "not base64!"
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        bad["proof"]["sha256"] = "0" * 64
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        bad["proposition"]["data"] += "\n"
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)

    def test_duplicate_assumptions_and_operations_are_rejected(self):
        bad = copy.deepcopy(artifact())
        bad["assumptions"].append(copy.deepcopy(bad["assumptions"][0]))
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        bad["subject"]["operations"].append(copy.deepcopy(bad["subject"]["operations"][0]))
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)

    def test_target_model_and_producer_fields_are_closed(self):
        bad = copy.deepcopy(artifact())
        bad["subject"]["target_model"] = {
            "id": "wasm32", "version": "1", "sha256": "b" * 64, "trusted": True,
        }
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)
        bad = copy.deepcopy(artifact())
        bad["producer"]["agent_assisted"] = "yes"
        with self.assertRaises(NovaError):
            validate_proof_artifact(bad)

    def test_artifact_size_is_bounded_before_canonical_serialization(self):
        with patch("nova.proof_artifact.MAX_ARTIFACT_BYTES", 128):
            with patch("nova.proof_artifact.json.dumps") as dumps:
                with self.assertRaises(NovaError):
                    canonical_artifact_bytes({"large": "x" * 1024})
                dumps.assert_not_called()

    def test_aggregate_envelope_budget_precedes_nested_base64_decoding(self):
        value = artifact()
        with patch("nova.proof_artifact.MAX_ARTIFACT_BYTES", 128):
            with patch("nova.proof_artifact.base64.b64decode") as decode:
                with self.assertRaises(NovaError):
                    validate_proof_artifact(value)
                decode.assert_not_called()

    def test_schema_is_closed_and_matches_runtime_format(self):
        schema_path = Path(__file__).resolve().parents[1] / "docs" / "schemas" / "nova-proof-artifact-0.1.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["format"]["const"], PROOF_ARTIFACT_FORMAT)
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("proof", schema["required"])

    def test_execution_receipt_remains_distinct_and_verifiable_without_proof_fields(self):
        module = parse_text(
            "module m\ngraph main {\n"
            "  value: i32 = const 7\n"
            "  out result = value\n"
            "}\n"
        )
        receipt = make_receipt(module)
        self.assertEqual(receipt["format"], "nova.receipt/0.1")
        self.assertNotIn("proof", receipt)
        self.assertNotIn("proposition", receipt)
        self.assertEqual(verify_receipt(receipt), [])
        proof = artifact()
        self.assertEqual(proof["format"], PROOF_ARTIFACT_FORMAT)
        self.assertNotEqual(proof["format"], receipt["format"])


if __name__ == "__main__":
    unittest.main()
