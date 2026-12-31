"""Typed agent artifacts for NOVA agent workflows (U14-2).

An artifact is a closed, versioned JSON envelope that names one concrete
workflow object: task, source, Core graph module, plan, patch, diagnostics,
test run, receipt, or proof reference. Payloads are validated against a small
explicit schema and the envelope carries a SHA-256 digest over the canonical
body (all fields except ``digest``).

Integrity here means the JSON bytes match the recorded digest and schema. It is
not authentication, authorship proof, or a claim that the referenced content or
proof is correct.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any

from .agent_protocol import canonical_json_bytes
from .errors import ErrorCategory, ErrorCode, NovaError

ARTIFACT_FORMAT = "nova.agent-artifact/0.1"
ARTIFACT_REPORT_FORMAT = "nova.agent-artifact-report/0.1"
ARTIFACT_KINDS = (
    "task",
    "source",
    "core",
    "plan",
    "patch",
    "diagnostics",
    "tests",
    "receipt",
    "proof",
)
MAX_ARTIFACT_BYTES = 1 * 1024 * 1024
MAX_LIST_ITEMS = 1024
MAX_STRING_CHARS = 16_384

ENVELOPE_FIELDS = frozenset({"format", "kind", "artifactId", "producer", "payload", "digest"})
PRODUCER_FIELDS = frozenset({"name", "version"})

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$"
_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$"
_PATH_PATTERN = r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$"
_DIGEST_PATTERN = r"^[0-9a-f]{64}$"
_ID_RE = re.compile(_ID_PATTERN)
_NAME_RE = re.compile(_NAME_PATTERN)
_PATH_RE = re.compile(_PATH_PATTERN)
_DIGEST_RE = re.compile(_DIGEST_PATTERN)

_TASK_STATUSES = ["open", "in_progress", "complete", "partial", "blocked"]
_SEVERITIES = ["error", "warning", "info"]
_TEST_STATUSES = ["passed", "failed", "error", "skipped", "unsupported"]
_RECEIPT_FORMATS = [
    "nova.receipt/0.1",
    "nova.receipt/0.2",
    "nova.receipt/0.3",
    "nova.signed-receipt/0.1",
    "nova.provided-receipt/0.1",
]
_PROOF_STATUSES = ["incomplete", "candidate"]


def _spec_string(min_chars: int = 1, max_chars: int = 512) -> dict[str, Any]:
    return {"type": "string", "min": min_chars, "max": max_chars}


def _spec_identifier() -> dict[str, Any]:
    return {"type": "identifier"}


def _spec_path() -> dict[str, Any]:
    return {"type": "path"}


def _spec_digest() -> dict[str, Any]:
    return {"type": "digest"}


def _spec_enum(values: list[str]) -> dict[str, Any]:
    return {"type": "enum", "values": list(values)}


def _spec_int(min_value: int = 0, max_value: int = 1_000_000_000) -> dict[str, Any]:
    return {"type": "int", "min": min_value, "max": max_value}


def _spec_array(items: dict[str, Any], min_items: int = 0, max_items: int = MAX_LIST_ITEMS) -> dict[str, Any]:
    return {"type": "array", "items": items, "min": min_items, "max": max_items}


def _spec_object(required: list[str], properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "required": list(required), "properties": dict(properties)}


_COUNTS_SPEC = _spec_object(
    ["total", "passed", "failed", "skipped", "unsupported"],
    {
        "total": _spec_int(0, 10_000_000),
        "passed": _spec_int(0, 10_000_000),
        "failed": _spec_int(0, 10_000_000),
        "skipped": _spec_int(0, 10_000_000),
        "unsupported": _spec_int(0, 10_000_000),
    },
)

_PAYLOAD_SPECS: dict[str, dict[str, Any]] = {
    "task": _spec_object(
        ["title", "status", "acceptanceCriteria"],
        {
            "title": _spec_string(1, 256),
            "status": _spec_enum(_TASK_STATUSES),
            "acceptanceCriteria": _spec_array(_spec_string(1, 512), 1, 256),
            "owns": _spec_array(_spec_path(), 0, 256),
            "dependsOn": _spec_array(_spec_identifier(), 0, 256),
        },
    ),
    "source": _spec_object(
        ["path", "language", "contentDigest", "byteLength"],
        {
            "path": _spec_path(),
            "language": _spec_string(1, 64),
            "contentDigest": _spec_digest(),
            "byteLength": _spec_int(0, 16 * 1024 * 1024 * 1024),
        },
    ),
    "core": _spec_object(
        ["graphFormat", "moduleDigest", "graphs"],
        {
            "graphFormat": _spec_enum(["nova.graph/0.1"]),
            "moduleDigest": _spec_digest(),
            "graphs": _spec_array(_spec_identifier(), 1, 256),
            "operations": _spec_array(_spec_string(1, 128), 0, 100_000),
        },
    ),
    "plan": _spec_object(
        ["steps"],
        {
            "steps": _spec_array(
                _spec_object(
                    ["id", "action", "target"],
                    {
                        "id": _spec_identifier(),
                        "action": _spec_identifier(),
                        "target": _spec_string(1, 1024),
                    },
                ),
                1,
                512,
            )
        },
    ),
    "patch": _spec_object(
        ["baseDigest", "entries"],
        {
            "baseDigest": _spec_digest(),
            "entries": _spec_array(
                _spec_object(
                    ["path", "change"],
                    {
                        "path": _spec_path(),
                        "change": _spec_enum(["added", "modified", "deleted"]),
                        "beforeDigest": _spec_digest(),
                        "afterDigest": _spec_digest(),
                        "diff": _spec_string(0, MAX_STRING_CHARS),
                    },
                ),
                1,
                1024,
            ),
        },
    ),
    "diagnostics": _spec_object(
        ["diagnostics"],
        {
            "diagnostics": _spec_array(
                _spec_object(
                    ["severity", "code", "message"],
                    {
                        "severity": _spec_enum(_SEVERITIES),
                        "code": _spec_string(1, 128),
                        "message": _spec_string(1, 4096),
                        "path": _spec_path(),
                        "line": _spec_int(1, 100_000_000),
                        "column": _spec_int(1, 1_000_000),
                    },
                ),
                0,
                10_000,
            )
        },
    ),
    "tests": _spec_object(
        ["command", "status", "counts"],
        {
            "command": _spec_array(_spec_string(1, 1024), 1, 256),
            "status": _spec_enum(_TEST_STATUSES),
            "counts": _COUNTS_SPEC,
            "logDigest": _spec_digest(),
        },
    ),
    "receipt": _spec_object(
        ["receiptFormat", "receiptDigest"],
        {
            "receiptFormat": _spec_enum(_RECEIPT_FORMATS),
            "receiptDigest": _spec_digest(),
            "summary": _spec_string(0, 1024),
        },
    ),
    "proof": _spec_object(
        ["proofFormat", "proofDigest", "formalStatus"],
        {
            "proofFormat": _spec_enum(["nova.proof-artifact/0.1"]),
            "proofDigest": _spec_digest(),
            "formalStatus": _spec_enum(_PROOF_STATUSES),
            "checkerId": _spec_string(1, 128),
        },
    ),
}

ENVELOPE_PRODUCER_SPEC = _spec_object(
    ["name", "version"],
    {"name": _spec_string(1, 64), "version": _spec_string(1, 64)},
)


def _fail(where: str, message: str) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.INVALID_INPUT,
        category=ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _validate_path(value: str, where: str) -> None:
    if len(value) > 1024:
        _fail(where, "path exceeds 1024 characters")
    if not _PATH_RE.fullmatch(value):
        _fail(where, "path must be a bounded relative POSIX-style path")
    for segment in value.split("/"):
        if segment in {"", ".", ".."}:
            _fail(where, "path must not contain empty, '.' or '..' segments")


def _validate_value(value: Any, spec: dict[str, Any], where: str) -> None:
    kind = spec["type"]
    if kind == "string":
        if type(value) is not str:
            _fail(where, "expected a string")
        if not spec["min"] <= len(value) <= spec["max"]:
            _fail(where, f"string length must be between {spec['min']} and {spec['max']}")
    elif kind == "identifier":
        if type(value) is not str or not _ID_RE.fullmatch(value):
            _fail(where, "expected a bounded identifier")
    elif kind == "path":
        if type(value) is not str:
            _fail(where, "expected a path string")
        _validate_path(value, where)
    elif kind == "digest":
        if type(value) is not str or not _DIGEST_RE.fullmatch(value):
            _fail(where, "expected a lowercase 64-hex SHA-256 digest")
    elif kind == "enum":
        if type(value) is not str or value not in spec["values"]:
            _fail(where, f"value must be one of {spec['values']!r}")
    elif kind == "int":
        if type(value) is not int:
            _fail(where, "expected an integer")
        if not spec["min"] <= value <= spec["max"]:
            _fail(where, f"integer must be between {spec['min']} and {spec['max']}")
    elif kind == "array":
        if type(value) is not list:
            _fail(where, "expected an array")
        if not spec["min"] <= len(value) <= spec["max"]:
            _fail(where, f"array length must be between {spec['min']} and {spec['max']}")
        for index, item in enumerate(value):
            _validate_value(item, spec["items"], f"{where}[{index}]")
    elif kind == "object":
        if type(value) is not dict:
            _fail(where, "expected an object")
        keys = set(value)
        missing = set(spec["required"]) - keys
        extra = keys - set(spec["properties"])
        if missing:
            _fail(where, f"missing required fields: {sorted(missing)!r}")
        if extra:
            _fail(where, f"unknown fields rejected: {sorted(extra)!r}")
        for key, item in value.items():
            _validate_value(item, spec["properties"][key], f"{where}.{key}")
    else:
        raise AssertionError(f"unknown schema type {kind!r}")


def _post_validate(kind: str, payload: dict[str, Any]) -> None:
    if kind == "task":
        owns = payload.get("owns", [])
        if len(set(owns)) != len(owns):
            _fail("payload.owns", "duplicate owned path")
        depends = payload.get("dependsOn", [])
        if len(set(depends)) != len(depends):
            _fail("payload.dependsOn", "duplicate dependency identifier")
    elif kind == "core":
        graphs = payload["graphs"]
        if len(set(graphs)) != len(graphs):
            _fail("payload.graphs", "duplicate graph name")
    elif kind == "plan":
        seen: set[str] = set()
        for index, step in enumerate(payload["steps"]):
            if step["id"] in seen:
                _fail(f"payload.steps[{index}].id", "duplicate step id")
            seen.add(step["id"])
    elif kind == "patch":
        seen_paths: set[str] = set()
        for index, entry in enumerate(payload["entries"]):
            where = f"payload.entries[{index}]"
            if entry["path"] in seen_paths:
                _fail(f"{where}.path", "duplicate patch entry path")
            seen_paths.add(entry["path"])
            change = entry["change"]
            if change == "added":
                if "beforeDigest" in entry or "afterDigest" not in entry:
                    _fail(where, "added entries require afterDigest and no beforeDigest")
            elif change == "modified":
                if "beforeDigest" not in entry or "afterDigest" not in entry:
                    _fail(where, "modified entries require beforeDigest and afterDigest")
                if entry["beforeDigest"] == entry["afterDigest"]:
                    _fail(where, "modified entry digests must differ")
            elif change == "deleted":
                if "beforeDigest" not in entry or "afterDigest" in entry:
                    _fail(where, "deleted entries require beforeDigest and no afterDigest")
    elif kind == "tests":
        counts = payload["counts"]
        total = counts["total"]
        addends = counts["passed"] + counts["failed"] + counts["skipped"] + counts["unsupported"]
        if addends != total:
            _fail("payload.counts", "counts must sum to total")
        status = payload["status"]
        if status == "passed" and (counts["failed"] != 0 or counts["passed"] == 0):
            _fail("payload.status", "passed status requires passed > 0 and failed == 0")
        if status == "failed" and counts["failed"] == 0:
            _fail("payload.status", "failed status requires failed > 0")


def _to_json_schema(spec: dict[str, Any]) -> dict[str, Any]:
    kind = spec["type"]
    if kind == "string":
        return {"type": "string", "minLength": spec["min"], "maxLength": spec["max"]}
    if kind == "identifier":
        return {"type": "string", "pattern": _ID_PATTERN}
    if kind == "path":
        return {"type": "string", "pattern": _PATH_PATTERN, "maxLength": 1024}
    if kind == "digest":
        return {"type": "string", "pattern": _DIGEST_PATTERN}
    if kind == "enum":
        return {"type": "string", "enum": list(spec["values"])}
    if kind == "int":
        return {"type": "integer", "minimum": spec["min"], "maximum": spec["max"]}
    if kind == "array":
        return {
            "type": "array",
            "minItems": spec["min"],
            "maxItems": spec["max"],
            "items": _to_json_schema(spec["items"]),
        }
    if kind == "object":
        properties = {name: _to_json_schema(child) for name, child in spec["properties"].items()}
        return {
            "type": "object",
            "additionalProperties": False,
            "required": list(spec["required"]),
            "properties": properties,
        }
    raise AssertionError(f"unknown schema type {kind!r}")


def artifact_schema(kind: str) -> dict[str, Any]:
    """Return the JSON Schema for a full artifact envelope of one kind."""
    if kind not in _PAYLOAD_SPECS:
        _fail("artifact kind", f"unknown artifact kind {kind!r}")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"urn:nova:agent-artifact-{kind}-0.1",
        "title": f"NOVA Agent Artifact {kind} 0.1",
        "type": "object",
        "additionalProperties": False,
        "required": ["format", "kind", "artifactId", "producer", "payload", "digest"],
        "properties": {
            "format": {"const": ARTIFACT_FORMAT},
            "kind": {"const": kind},
            "artifactId": {"type": "string", "pattern": _ID_PATTERN},
            "producer": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "version"],
                "properties": {
                    "name": {"type": "string", "minLength": 1, "maxLength": 64, "pattern": _NAME_PATTERN},
                    "version": {"type": "string", "minLength": 1, "maxLength": 64, "pattern": _NAME_PATTERN},
                },
            },
            "payload": _to_json_schema(_PAYLOAD_SPECS[kind]),
            "digest": {"type": "string", "pattern": _DIGEST_PATTERN},
        },
        "description": (
            "Closed NOVA agent artifact envelope. Payload validation is bounded; "
            "the digest binds canonical JSON bytes but is not authentication."
        ),
    }


def _validate_producer(producer: Any) -> None:
    if type(producer) is not dict or set(producer) != PRODUCER_FIELDS:
        _fail("producer", "producer must contain exactly name and version")
    for field in ("name", "version"):
        value = producer[field]
        if type(value) is not str or not _NAME_RE.fullmatch(value):
            _fail(f"producer.{field}", "expected a bounded name/version token")


def _validate_payload(kind: str, payload: Any) -> None:
    if kind not in _PAYLOAD_SPECS:
        _fail("kind", f"unknown artifact kind {kind!r}; expected one of {list(ARTIFACT_KINDS)!r}")
    _validate_value(payload, _PAYLOAD_SPECS[kind], "payload")
    _post_validate(kind, payload)


def _body_for_digest(value: dict[str, Any]) -> dict[str, Any]:
    return {key: value[key] for key in ("format", "kind", "artifactId", "producer", "payload")}


def artifact_digest(value: dict[str, Any]) -> str:
    """Validate the artifact and return the SHA-256 digest of its canonical body."""
    validated = validate_artifact({**value, "digest": "0" * 64}, check_digest=False)
    body = _body_for_digest(validated)
    return hashlib.sha256(canonical_json_bytes(body, "agent artifact body")).hexdigest()


def make_artifact(
    kind: str,
    artifact_id: str,
    payload: dict[str, Any],
    *,
    producer: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build and validate an artifact envelope with a computed digest."""
    producer_value = producer if producer is not None else {"name": "nova", "version": "0.1.0"}
    if type(artifact_id) is not str or not _ID_RE.fullmatch(artifact_id):
        _fail("artifactId", "expected a bounded identifier")
    _validate_producer(producer_value)
    payload_copy = copy.deepcopy(payload)
    _validate_payload(kind, payload_copy)
    body = {
        "format": ARTIFACT_FORMAT,
        "kind": kind,
        "artifactId": artifact_id,
        "producer": copy.deepcopy(producer_value),
        "payload": payload_copy,
    }
    artifact = {
        **body,
        "digest": hashlib.sha256(
            canonical_json_bytes(body, "agent artifact body")
        ).hexdigest(),
    }
    return validate_artifact(artifact)


def validate_artifact(value: Any, *, check_digest: bool = True) -> dict[str, Any]:
    """Validate an artifact envelope and return a defensive deep copy.

    With ``check_digest=False`` the digest is validated as a string field but
    not compared to the computed body digest (used internally while hashing).
    """
    if type(value) is not dict:
        _fail("artifact", "artifact must be a JSON object")
    keys = set(value)
    if keys != ENVELOPE_FIELDS:
        missing = sorted(ENVELOPE_FIELDS - keys)
        extra = sorted(keys - ENVELOPE_FIELDS)
        _fail("artifact", f"envelope fields mismatch; missing={missing!r} extra={extra!r}")
    if value["format"] != ARTIFACT_FORMAT:
        _fail("artifact.format", f"unsupported artifact format {value['format']!r}")
    kind = value["kind"]
    if type(kind) is not str or kind not in ARTIFACT_KINDS:
        _fail("artifact.kind", f"unknown artifact kind {kind!r}")
    artifact_id = value["artifactId"]
    if type(artifact_id) is not str or not _ID_RE.fullmatch(artifact_id):
        _fail("artifact.artifactId", "expected a bounded identifier")
    _validate_producer(value["producer"])
    _validate_payload(kind, value["payload"])
    digest = value["digest"]
    if type(digest) is not str or not _DIGEST_RE.fullmatch(digest):
        _fail("artifact.digest", "expected a lowercase 64-hex SHA-256 digest")
    canonical_json_bytes(value, "agent artifact")
    if check_digest:
        body = _body_for_digest(value)
        expected = hashlib.sha256(canonical_json_bytes(body, "agent artifact body")).hexdigest()
        if digest != expected:
            _fail("artifact.digest", "artifact digest does not match the canonical body")
    return copy.deepcopy(value)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            _fail("artifact JSON", f"duplicate object key {key!r}")
        result[key] = value
    return result


def encode_artifact(artifact: dict[str, Any]) -> bytes:
    """Validate an artifact and return canonical UTF-8 JSON bytes."""
    validated = validate_artifact(artifact)
    return canonical_json_bytes(validated, "agent artifact")


def decode_artifact(data: bytes | str) -> dict[str, Any]:
    """Decode bounded JSON bytes (rejecting duplicate keys) and validate the artifact."""
    if isinstance(data, str):
        raw = data.encode("utf-8", errors="strict")
    elif isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
    else:
        _fail("artifact JSON", "expected bytes or str")
    if len(raw) > MAX_ARTIFACT_BYTES:
        _fail("artifact JSON", f"artifact exceeds {MAX_ARTIFACT_BYTES} bytes")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        _fail("artifact JSON", "artifact bytes must be valid UTF-8")
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)),
        )
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        _fail("artifact JSON", f"invalid JSON artifact ({type(exc).__name__})")
    return validate_artifact(parsed)


def artifact_report(value: Any) -> dict[str, Any]:
    """Validate an artifact and return a bounded integrity report (not a proof)."""
    validated = validate_artifact(value)
    return {
        "format": ARTIFACT_REPORT_FORMAT,
        "kind": validated["kind"],
        "artifactId": validated["artifactId"],
        "digest": validated["digest"],
        "digestValid": True,
        "payloadValid": True,
        "authenticated": False,
        "formalProof": False,
    }


def artifact_payload_fields(kind: str) -> dict[str, Any]:
    """Return a copy of the declared payload schema for a kind (metadata helper)."""
    if kind not in _PAYLOAD_SPECS:
        _fail("artifact kind", f"unknown artifact kind {kind!r}")
    return copy.deepcopy(_PAYLOAD_SPECS[kind])


def artifact_summary() -> dict[str, Any]:
    """Return a small machine-readable summary of the artifact contract."""
    return {
        "format": ARTIFACT_FORMAT,
        "report_formats": [ARTIFACT_REPORT_FORMAT],
        "kinds": [
            {
                "kind": kind,
                "required": list(_PAYLOAD_SPECS[kind]["required"]),
                "fields": sorted(_PAYLOAD_SPECS[kind]["properties"]),
            }
            for kind in ARTIFACT_KINDS
        ],
        "limits": {
            "max_bytes": MAX_ARTIFACT_BYTES,
            "max_list_items": MAX_LIST_ITEMS,
            "max_string_chars": MAX_STRING_CHARS,
        },
        "non_claims": [
            "digest binds canonical bytes; it is not authentication or authorship",
            "proof artifacts are references only; formalProof is always false",
            "patch payloads describe a change; they do not apply it",
        ],
    }
