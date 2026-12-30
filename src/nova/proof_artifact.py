"""Strict envelope validation for NOVA proof artifacts.

This module validates the shape and content digests of a proposed proof artifact.
It is intentionally NOT a proof checker: a well-formed artifact always remains
formally incomplete until a separately identified checker accepts its proposition.
Execution receipts remain a distinct format in nova.receipt.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError

PROOF_ARTIFACT_FORMAT = "nova.proof-artifact/0.1"
PROOF_ARTIFACT_REPORT_FORMAT = "nova.proof-artifact-report/0.2"
PROOF_STATUS_INCOMPLETE = "incomplete"
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_PAYLOAD_BYTES = 8 * 1024 * 1024
MAX_ASSUMPTIONS = 1024
MAX_OPERATIONS = 100_000
MAX_JSON_DEPTH = 32
MAX_JSON_NODES = 100_000

_CLAIM_KINDS = {
    "functional-correctness",
    "memory-resource-safety",
    "termination",
    "effect-authority-safety",
    "compiler-refinement",
    "target-correspondence",
}
_ASSUMPTION_KINDS = {
    "axiom",
    "external-contract",
    "environment",
    "target-model",
    "foreign-function",
}
_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_TEXT = re.compile(r"^\S[\s\S]{0,255}$")
_TOP_FIELDS = {
    "format", "claim_kind", "subject", "proposition", "assumptions", "proof", "producer"
}
_PAYLOAD_FIELDS = {"language", "version", "encoding", "sha256", "data"}
_OPERATION_FIELDS = {"id", "semantic_version"}
_ASSUMPTION_FIELDS = {"id", "kind", "statement", "source"}
_PROOF_FIELDS = {"format", "version", "encoding", "sha256", "data"}
_PRODUCER_REQUIRED = {"tool", "version"}
_PRODUCER_ALLOWED = {"tool", "version", "agent_assisted"}


def _fail(where: str, message: str, *, unsupported: bool = False) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.UNSUPPORTED_OPERATION if unsupported else ErrorCode.INVALID_INPUT,
        category=ErrorCategory.UNSUPPORTED if unsupported else ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _require_text(value: Any, where: str) -> str:
    if type(value) is not str or not value or not _TEXT.fullmatch(value):
        _fail(where, "must be a non-empty plain string of at most 256 characters.")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        _fail(where, "must contain valid Unicode scalar values.")
    return value


def _require_digest(value: Any, where: str) -> str:
    if type(value) is not str or not _SHA256.fullmatch(value):
        _fail(where, "must be a lowercase SHA-256 hexadecimal digest.")
    return value


def _decode_hashed_payload(value: Any, where: str, *, payload_fields: set[str]) -> bytes:
    if type(value) is not dict or set(value) != payload_fields:
        _fail(where, f"must contain exactly these fields: {', '.join(sorted(payload_fields))}.")
    _require_text(value["language"] if "language" in value else value["format"], f"{where}.language")
    if "language" in value:
        _require_text(value["version"], f"{where}.version")
    else:
        _require_text(value["version"], f"{where}.version")
    if value["encoding"] != "base64":
        _fail(f"{where}.encoding", "only canonical base64 is supported.", unsupported=True)
    expected = _require_digest(value["sha256"], f"{where}.sha256")
    data = value["data"]
    if type(data) is not str:
        _fail(f"{where}.data", "must be a base64 string.")
    # Bound the encoded form before allocating decoded bytes.
    max_encoded = 4 * ((MAX_PAYLOAD_BYTES + 2) // 3)
    if len(data) > max_encoded:
        _fail(f"{where}.data", f"exceeds the {MAX_PAYLOAD_BYTES}-byte decoded payload limit.")
    try:
        decoded = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        _fail(f"{where}.data", "is not valid base64.")
    if len(decoded) > MAX_PAYLOAD_BYTES:
        _fail(f"{where}.data", f"exceeds the {MAX_PAYLOAD_BYTES}-byte decoded payload limit.")
    if base64.b64encode(decoded).decode("ascii") != data:
        _fail(f"{where}.data", "must use canonical padded base64.")
    actual = hashlib.sha256(decoded).hexdigest()
    if actual != expected:
        _fail(f"{where}.sha256", "does not match the decoded payload.")
    return decoded


def _validate_payload(value: Any, where: str) -> None:
    _decode_hashed_payload(value, where, payload_fields=_PAYLOAD_FIELDS)


def _validate_operation(value: Any, index: int) -> tuple[str, str]:
    where = f"proof artifact.subject.operations[{index}]"
    if type(value) is not dict or set(value) != _OPERATION_FIELDS:
        _fail(where, "must contain exactly id and semantic_version.")
    return (
        _require_text(value["id"], f"{where}.id"),
        _require_text(value["semantic_version"], f"{where}.semantic_version"),
    )


def _validate_subject(value: Any) -> None:
    where = "proof artifact.subject"
    required = {"module_format", "module_sha256", "core_semantic_version", "graph", "operations"}
    allowed = required | {"target_model"}
    if type(value) is not dict or not required.issubset(value) or not set(value).issubset(allowed):
        _fail(where, "has missing or unknown fields.")
    for key in ("module_format", "core_semantic_version", "graph"):
        _require_text(value[key], f"{where}.{key}")
    _require_digest(value["module_sha256"], f"{where}.module_sha256")
    operations = value["operations"]
    if type(operations) is not list or len(operations) > MAX_OPERATIONS:
        _fail(f"{where}.operations", f"must be an array of at most {MAX_OPERATIONS} entries.")
    parsed = [_validate_operation(item, index) for index, item in enumerate(operations)]
    if len(parsed) != len(set(parsed)):
        _fail(f"{where}.operations", "contains duplicate operation/version pairs.")
    if "target_model" in value:
        target = value["target_model"]
        target_fields = {"id", "version", "sha256"}
        if type(target) is not dict or set(target) != target_fields:
            _fail(f"{where}.target_model", "must contain exactly id, version and sha256.")
        _require_text(target["id"], f"{where}.target_model.id")
        _require_text(target["version"], f"{where}.target_model.version")
        _require_digest(target["sha256"], f"{where}.target_model.sha256")


def _validate_assumption(value: Any, index: int) -> None:
    where = f"proof artifact.assumptions[{index}]"
    if type(value) is not dict or set(value) != _ASSUMPTION_FIELDS:
        _fail(where, "must contain exactly id, kind, statement and source.")
    _require_text(value["id"], f"{where}.id")
    if type(value["kind"]) is not str or value["kind"] not in _ASSUMPTION_KINDS:
        _fail(f"{where}.kind", "is not a supported assumption kind.", unsupported=True)
    _validate_payload(value["statement"], f"{where}.statement")
    _require_text(value["source"], f"{where}.source")


def _validate_proof(value: Any) -> bytes:
    where = "proof artifact.proof"
    if type(value) is not dict or set(value) != _PROOF_FIELDS:
        _fail(where, "must contain exactly format, version, encoding, sha256 and data.")
    _require_text(value["format"], f"{where}.format")
    _require_text(value["version"], f"{where}.version")
    return _decode_hashed_payload(value, where, payload_fields=_PROOF_FIELDS)


def _validate_producer(value: Any) -> None:
    where = "proof artifact.producer"
    if type(value) is not dict or not _PRODUCER_REQUIRED.issubset(value) or not set(value).issubset(_PRODUCER_ALLOWED):
        _fail(where, "has missing or unknown fields.")
    _require_text(value["tool"], f"{where}.tool")
    _require_text(value["version"], f"{where}.version")
    if "agent_assisted" in value and type(value["agent_assisted"]) is not bool:
        _fail(f"{where}.agent_assisted", "must be a boolean.")


def _string_json_size(value: str) -> int:
    """Upper-bound encoded UTF-8 JSON string length without allocating bytes."""
    total = 2
    for character in value:
        codepoint = ord(character)
        if 0xD800 <= codepoint <= 0xDFFF:
            _fail("proof artifact", "contains an invalid Unicode scalar string.")
        if codepoint < 0x20:
            total += 6
        elif codepoint in (0x22, 0x5C):
            total += 2
        elif codepoint <= 0x7F:
            total += 1
        elif codepoint <= 0x7FF:
            total += 2
        elif codepoint <= 0xFFFF:
            total += 3
        else:
            total += 4
        if total > MAX_ARTIFACT_BYTES:
            _fail("proof artifact", f"JSON string exceeds {MAX_ARTIFACT_BYTES} bytes.")
    return total


def _validate_json_tree(value: Any) -> None:
    stack = [(value, 0)]
    nodes = 0
    encoded_upper_bound = 2
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > MAX_JSON_NODES:
            _fail("proof artifact", f"JSON tree exceeds {MAX_JSON_NODES} nodes.")
        if depth > MAX_JSON_DEPTH:
            _fail("proof artifact", f"JSON tree exceeds depth {MAX_JSON_DEPTH}.")
        if current is None:
            encoded_upper_bound += 4
        elif type(current) is bool:
            encoded_upper_bound += 5
        elif type(current) is str:
            encoded_upper_bound += _string_json_size(current)
        elif type(current) is int:
            encoded_upper_bound += max(1, (abs(current).bit_length() * 30103 + 99999) // 100000) + 1
        elif type(current) is float:
            if not math.isfinite(current):
                _fail("proof artifact", "contains a non-finite JSON number.")
            encoded_upper_bound += 32
        elif type(current) is list:
            encoded_upper_bound += len(current) + 2
            stack.extend((item, depth + 1) for item in current)
        elif type(current) is dict:
            encoded_upper_bound += len(current) * 2 + 2
            for key, item in current.items():
                if type(key) is not str:
                    _fail("proof artifact", "object keys must be strings.")
                encoded_upper_bound += _string_json_size(key) + 1
                stack.append((item, depth + 1))
        else:
            _fail("proof artifact", f"contains a non-JSON value of type {type(current).__name__}.")
        if encoded_upper_bound > MAX_ARTIFACT_BYTES:
            _fail("proof artifact", f"JSON tree exceeds {MAX_ARTIFACT_BYTES} bytes.")


def canonical_artifact_bytes(value: Any) -> bytes:
    """Canonical, bounded encoding used only to identify the artifact envelope."""
    _validate_json_tree(value)
    try:
        data = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        _fail("proof artifact", "cannot be encoded as canonical UTF-8 JSON.")
    if len(data) > MAX_ARTIFACT_BYTES:
        _fail("proof artifact", f"exceeds {MAX_ARTIFACT_BYTES} bytes.")
    return data


def validate_proof_artifact(value: Any) -> dict[str, Any]:
    """Validate envelope and payload digests. This never declares a proof as checked."""
    where = "proof artifact"
    if type(value) is not dict or set(value) != _TOP_FIELDS:
        _fail(where, "must contain exactly the v0.1 envelope fields.")
    # Bound the complete untrusted envelope before decoding any nested base64
    # payload. Per-payload limits alone would allow repeated large payloads
    # to consume substantial CPU before the aggregate envelope limit rejects.
    _validate_json_tree(value)
    if value["format"] != PROOF_ARTIFACT_FORMAT:
        _fail(where, "unsupported proof artifact format.", unsupported=True)
    if type(value["claim_kind"]) is not str or value["claim_kind"] not in _CLAIM_KINDS:
        _fail(f"{where}.claim_kind", "is not a supported claim kind.", unsupported=True)
    _validate_subject(value["subject"])
    _validate_payload(value["proposition"], f"{where}.proposition")
    assumptions = value["assumptions"]
    if type(assumptions) is not list or len(assumptions) > MAX_ASSUMPTIONS:
        _fail(f"{where}.assumptions", f"must be an array of at most {MAX_ASSUMPTIONS} entries.")
    assumption_ids: list[str] = []
    for index, assumption in enumerate(assumptions):
        _validate_assumption(assumption, index)
        assumption_ids.append(assumption["id"])
    if len(assumption_ids) != len(set(assumption_ids)):
        _fail(f"{where}.assumptions", "assumption identifiers must be unique.")
    _validate_proof(value["proof"])
    _validate_producer(value["producer"])
    canonical_artifact_bytes(value)
    return value


def proof_artifact_report(value: Any) -> dict[str, Any]:
    """Report envelope integrity and a bounded derivation check, never semantic proof of the subject."""
    artifact = validate_proof_artifact(value)
    from .proof_checker import CHECKER_ID, CHECKER_VERSION, check_proof_artifact

    try:
        proof_check = check_proof_artifact(artifact)
    except NovaError as error:
        status = "unsupported" if error.code == ErrorCode.UNSUPPORTED_OPERATION else "rejected"
        proof_check = {"status": status, "reason": str(error)[:512]}
    return {
        "format": PROOF_ARTIFACT_REPORT_FORMAT,
        "artifact_sha256": hashlib.sha256(canonical_artifact_bytes(artifact)).hexdigest(),
        "envelope_valid": True,
        "payload_digests_valid": True,
        "formal_status": PROOF_STATUS_INCOMPLETE,
        "checker": {"id": CHECKER_ID, "version": CHECKER_VERSION},
        "proof_check": proof_check,
        "reason": (
            "The bounded propositional kernel checks a derivation only relative to the explicit "
            "assumptions. It does not establish that the subject graph or executable has the "
            "proposition's semantics, nor that external assumptions are true."
        ),
    }
