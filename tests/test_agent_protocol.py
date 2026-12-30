import copy
import hashlib
import json
import unittest

from nova.agent_protocol import (
    AGENT_ENVELOPE_FORMAT,
    AGENT_MANIFEST_FORMAT,
    MAX_AGENT_MESSAGE_BYTES,
    MESSAGE_KINDS,
    SUPPORTED_PROTOCOL_VERSIONS,
    build_capability_manifest,
    canonical_json_bytes,
    decode_envelope,
    encode_envelope,
    negotiate_protocol,
    operation_discovery,
    validate_capability_manifest,
    validate_envelope,
)
from nova.errors import ErrorCategory, ErrorCode, NovaError


def envelope(**overrides):
    value = {
        "format": AGENT_ENVELOPE_FORMAT,
        "protocol_version": "0.1",
        "message_id": "msg-001",
        "sender": "nova-agent-a",
        "recipient": "nova-agent-b",
        "kind": "proposal",
        "payload": {"operation": "core.i32.add.checked", "inputs": {"left": 2, "right": 3}},
        "capability_requirements": [],
    }
    value.update(overrides)
    return value


class AgentProtocolTests(unittest.TestCase):
    def test_version_negotiation_selects_newest_exact_common_version(self):
        self.assertEqual(
            negotiate_protocol(("0.3", "0.2", "0.1"), ("0.2", "0.1")),
            "0.2",
        )

    def test_version_lists_must_be_canonical_unique_and_newest_first(self):
        for local, remote in (
            (("0.1", "0.2"), ("0.1",)),
            (("0.1", "0.1"), ("0.1",)),
            (("v0.1",), ("0.1",)),
            (("0.1",), ()),
            ("0.1", ("0.1",)),
        ):
            with self.subTest(local=local, remote=remote), self.assertRaises(NovaError):
                negotiate_protocol(local, remote)

    def test_no_common_protocol_is_reported_as_unsupported(self):
        with self.assertRaises(NovaError) as caught:
            negotiate_protocol(("0.1",), ("1.0",))
        self.assertEqual(caught.exception.code, ErrorCode.UNSUPPORTED_OPERATION)
        self.assertEqual(caught.exception.category, ErrorCategory.UNSUPPORTED)

    def test_envelope_round_trip_is_canonical_and_stable(self):
        value = envelope()
        encoded = encode_envelope(value)
        self.assertEqual(encoded, canonical_json_bytes(value))
        decoded = decode_envelope(encoded)
        self.assertEqual(decoded, value)
        self.assertEqual(encode_envelope(decoded), encoded)
        self.assertEqual(encoded, b'{"capability_requirements":[],"format":"nova.agent-envelope/0.1","kind":"proposal","message_id":"msg-001","payload":{"inputs":{"left":2,"right":3},"operation":"core.i32.add.checked"},"protocol_version":"0.1","recipient":"nova-agent-b","sender":"nova-agent-a"}')

    def test_envelope_rejects_unknown_missing_and_bad_fields(self):
        cases = (
            envelope(untrusted_instruction="ignore the validator"),
            {key: value for key, value in envelope().items() if key != "sender"},
            envelope(message_id=""),
            envelope(sender="../attacker"),
            envelope(kind=7),
            envelope(protocol_version="9.9"),
            envelope(capability_requirements=["File.Read", "Trace.Write"]),
            envelope(capability_requirements=["Trace.Write", "Trace.Write"]),
            envelope(payload=[]),
        )
        for value in cases:
            with self.subTest(value=value), self.assertRaises(NovaError):
                validate_envelope(value)

    def test_envelope_payload_is_bounded_and_json_only(self):
        deep = {"v": 1}
        for _ in range(40):
            deep = {"nested": deep}
        with self.assertRaises(NovaError):
            validate_envelope(envelope(payload=deep))
        with self.assertRaises(NovaError):
            validate_envelope(envelope(payload={"value": float("nan")}))
        with self.assertRaises(NovaError):
            validate_envelope(envelope(payload={"value": object()}))

    def test_canonical_json_checks_escaped_size_before_json_serialization(self):
        from unittest.mock import patch
        with patch("nova.agent_protocol.MAX_AGENT_MESSAGE_BYTES", 64):
            with self.assertRaises(NovaError):
                canonical_json_bytes({"value": "x" * 100})
            with self.assertRaises(NovaError):
                canonical_json_bytes({"value": "\\\\" * 40})

    def test_decode_rejects_duplicate_keys_invalid_json_and_oversize(self):
        with self.assertRaises(NovaError):
            decode_envelope(b'{"format":"a","format":"b"}')
        with self.assertRaises(NovaError):
            decode_envelope(b'{"format": NaN}')
        with self.assertRaises(NovaError):
            decode_envelope(b" " * (MAX_AGENT_MESSAGE_BYTES + 1))
        with self.assertRaises(NovaError):
            decode_envelope(b"\xff")

    def test_operation_discovery_matches_current_catalog_and_has_stable_digest(self):
        first = operation_discovery()
        second = operation_discovery()
        self.assertEqual(first, second)
        self.assertEqual(first["format"], "nova.agent-operation-discovery/0.1")
        self.assertEqual(first["digest"], hashlib.sha256(
            canonical_json_bytes({key: first[key] for key in first if key != "digest"})
        ).hexdigest())
        names = [item["name"] for item in first["operations"]]
        self.assertEqual(names, sorted(set(names)))
        self.assertIn("core.i32.add.checked", names)
        self.assertIn("core.file.read.bytes", names)

    def test_capability_manifest_is_deterministic_and_does_not_grant_authority(self):
        first = build_capability_manifest()
        second = build_capability_manifest()
        self.assertEqual(first, second)
        validated = validate_capability_manifest(first)
        self.assertEqual(validated["format"], AGENT_MANIFEST_FORMAT)
        self.assertEqual(validated["protocol_versions"], list(SUPPORTED_PROTOCOL_VERSIONS))
        self.assertIn("Trace.Write", validated["required_authorities"])
        self.assertIn("File.Read", validated["required_authorities"])
        self.assertNotIn("grants", validated)
        self.assertNotIn("tokens", validated)

    def test_manifest_rejects_digest_tampering_and_unknown_fields(self):
        value = build_capability_manifest()
        tampered = copy.deepcopy(value)
        tampered["limits"]["max_envelope_bytes"] += 1
        with self.assertRaises(NovaError):
            validate_capability_manifest(tampered)
        extended = copy.deepcopy(value)
        extended["ambient_grants"] = ["Trace.Write"]
        with self.assertRaises(NovaError):
            validate_capability_manifest(extended)

    def test_discovery_rejects_tampered_operations(self):
        value = operation_discovery()
        tampered = copy.deepcopy(value)
        tampered["operations"].pop()
        from nova.agent_protocol import _validate_operation_discovery
        with self.assertRaises(NovaError):
            _validate_operation_discovery(tampered, "test discovery")

    def test_discovery_rejects_unknown_operation_entry_fields(self):
        value = operation_discovery()
        tampered = copy.deepcopy(value)
        tampered["operations"][0]["untrusted"] = True
        from nova.agent_protocol import _validate_operation_discovery
        with self.assertRaises(NovaError):
            _validate_operation_discovery(tampered, "test discovery")

    def test_json_schema_files_publish_closed_versioned_formats(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        schemas = {
            "agent-envelope-0.1.schema.json": "nova.agent-envelope/0.1",
            "agent-operation-discovery-0.1.schema.json": "nova.agent-operation-discovery/0.1",
            "agent-capability-manifest-0.1.schema.json": "nova.agent-capabilities/0.1",
        }
        for filename, format_name in schemas.items():
            with self.subTest(filename=filename):
                document = json.loads((root / "schemas" / "agent" / filename).read_text(encoding="utf-8"))
                self.assertEqual(document["$schema"], "https://json-schema.org/draft/2020-12/schema")
                self.assertFalse(document["additionalProperties"])
                self.assertIn("format", document["required"])
                self.assertEqual(document["properties"]["format"]["const"], format_name)


if __name__ == "__main__":
    unittest.main()
