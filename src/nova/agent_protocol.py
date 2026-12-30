"""Provider-neutral NOVA agent envelope and capability discovery primitives.

This is a protocol-schema/validation slice. It does not authenticate peers, sign
messages, grant host capabilities, or execute remote proposals.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Sequence
from typing import Any

from .catalog import build_catalog
from .core import OP_EFFECTS
from .errors import ErrorCategory, ErrorCode, NovaError
from .json_limits import preflight_json_tokens

AGENT_ENVELOPE_FORMAT = "nova.agent-envelope/0.1"
AGENT_MANIFEST_FORMAT = "nova.agent-capabilities/0.1"
AGENT_DISCOVERY_FORMAT = "nova.agent-operation-discovery/0.1"
SUPPORTED_PROTOCOL_VERSIONS = ("0.1",)
MESSAGE_KINDS = frozenset({"proposal", "patch", "test-report", "review", "status"})
MAX_AGENT_MESSAGE_BYTES = 1 * 1024 * 1024
MAX_AGENT_PAYLOAD_DEPTH = 32
MAX_AGENT_JSON_NODES = 100_000
MAX_PROTOCOL_VERSIONS = 16
MAX_DISCOVERY_OPERATIONS = 100_000

_VERSION = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_PEER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_MESSAGE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_AUTHORITY = re.compile(r"^[A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]*$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")

_ENVELOPE_FIELDS = {
    "format", "protocol_version", "message_id", "sender", "recipient",
    "kind", "payload", "capability_requirements",
}
_DISCOVERY_FIELDS = {"format", "catalog_format", "catalog_digest", "operations", "digest"}
_MANIFEST_FIELDS = {
    "format", "protocol_versions", "operation_discovery",
    "required_authorities", "limits", "digest",
}


def _fail(where: str, message: str, *, unsupported: bool = False) -> None:
    code = ErrorCode.UNSUPPORTED_OPERATION if unsupported else ErrorCode.INVALID_INPUT
    category = ErrorCategory.UNSUPPORTED if unsupported else ErrorCategory.VALIDATION
    raise NovaError(
        f"{where}: {message}",
        code=code,
        category=category,
        payload={"where": where},
    )


def _version_tuple(value: Any, where: str) -> tuple[int, int]:
    if type(value) is not str:
        _fail(where, "protocol version must be a string.")
    match = _VERSION.fullmatch(value)
    if not match:
        _fail(where, "protocol version must use canonical major.minor notation.")
    return int(match.group(1)), int(match.group(2))


def _validate_version_list(values: Any, where: str) -> tuple[str, ...]:
    if type(values) not in (list, tuple) or not values:
        _fail(where, "protocol versions must be a non-empty array.")
    if len(values) > MAX_PROTOCOL_VERSIONS:
        _fail(where, f"protocol version list exceeds {MAX_PROTOCOL_VERSIONS} entries.")
    parsed = [_version_tuple(value, where) for value in values]
    if len(set(values)) != len(values):
        _fail(where, "protocol version list contains duplicates.")
    if parsed != sorted(parsed, reverse=True):
        _fail(where, "protocol versions must be sorted newest first.")
    return tuple(values)


def negotiate_protocol(
    local_versions: Sequence[str],
    remote_versions: Sequence[str],
) -> str:
    """Select the newest exact protocol version shared by both peers."""
    local = _validate_version_list(local_versions, "local_versions")
    remote = _validate_version_list(remote_versions, "remote_versions")
    common = set(local).intersection(remote)
    if not common:
        _fail(
            "protocol negotiation",
            "peers have no common supported protocol version.",
            unsupported=True,
        )
    return max(common, key=lambda value: _version_tuple(value, "protocol negotiation"))


def _bounded_string_json_size(value: str, where: str) -> int:
    """Upper-bound UTF-8 JSON string bytes without allocating encoded copies."""
    total = 2  # surrounding quotes
    for character in value:
        codepoint = ord(character)
        if 0xD800 <= codepoint <= 0xDFFF:
            _fail(where, "JSON strings must contain valid Unicode scalar values.")
        if codepoint < 0x20:
            total += 6  # \\u00XX escape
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
        if total > MAX_AGENT_MESSAGE_BYTES:
            _fail(where, f"JSON string exceeds the {MAX_AGENT_MESSAGE_BYTES}-byte message budget.")
    return total


def _validate_json_tree(value: Any, where: str) -> None:
    """Reject non-JSON values and bound encoded size before json.dumps allocates."""
    stack: list[tuple[Any, int]] = [(value, 0)]
    nodes = 0
    encoded_upper_bound = 2  # object/array punctuation allowance
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > MAX_AGENT_JSON_NODES:
            _fail(where, f"JSON value exceeds {MAX_AGENT_JSON_NODES} nodes.")
        if depth > MAX_AGENT_PAYLOAD_DEPTH:
            _fail(where, f"JSON value exceeds nesting depth {MAX_AGENT_PAYLOAD_DEPTH}.")
        if current is None:
            encoded_upper_bound += 4
        elif type(current) is bool:
            encoded_upper_bound += 5
        elif type(current) is str:
            encoded_upper_bound += _bounded_string_json_size(current, where)
        elif type(current) is int:
            # An integer with b bits needs at most ceil(b * log10(2)) decimal
            # digits; reject obviously oversized values without converting to text.
            encoded_upper_bound += max(1, (abs(current).bit_length() * 30103 + 99999) // 100000) + 1
        elif type(current) is float:
            if not math.isfinite(current):
                _fail(where, "JSON numbers must be finite.")
            encoded_upper_bound += 32
        elif type(current) is list:
            encoded_upper_bound += len(current) + 2
            stack.extend((item, depth + 1) for item in current)
        elif type(current) is dict:
            encoded_upper_bound += len(current) * 2 + 2
            for key, item in current.items():
                if type(key) is not str:
                    _fail(where, "JSON object keys must be strings.")
                encoded_upper_bound += _bounded_string_json_size(key, where) + 1
                stack.append((item, depth + 1))
        else:
            _fail(where, f"unsupported JSON value type {type(current).__name__!r}.")
        if encoded_upper_bound > MAX_AGENT_MESSAGE_BYTES:
            _fail(where, f"JSON value exceeds the {MAX_AGENT_MESSAGE_BYTES}-byte message budget.")


def canonical_json_bytes(value: Any, where: str = "agent JSON") -> bytes:
    """Encode a bounded JSON value with deterministic UTF-8 canonicalization."""
    _validate_json_tree(value, where)
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError) as exc:
        _fail(where, f"value cannot be encoded as canonical JSON ({type(exc).__name__}).")
    if len(encoded) > MAX_AGENT_MESSAGE_BYTES:
        _fail(where, f"encoded message exceeds {MAX_AGENT_MESSAGE_BYTES} bytes.")
    return encoded


def _digest(value: Any, where: str) -> str:
    return hashlib.sha256(canonical_json_bytes(value, where)).hexdigest()


def operation_discovery() -> dict[str, Any]:
    """Return a deterministic snapshot of the registered Core operation catalog."""
    catalog = build_catalog()
    payload = {
        "format": AGENT_DISCOVERY_FORMAT,
        "catalog_format": catalog["format"],
        "catalog_digest": _digest(catalog, "Core operation catalog"),
        "operations": catalog["operations"],
    }
    return {**payload, "digest": _digest(payload, "agent operation discovery")}


def _validate_operation_discovery(value: Any, where: str) -> dict[str, Any]:
    if type(value) is not dict or set(value) != _DISCOVERY_FIELDS:
        _fail(where, "operation discovery must contain exactly the declared fields.")
    if value["format"] != AGENT_DISCOVERY_FORMAT:
        _fail(where, "unsupported operation discovery format.", unsupported=True)
    if type(value["catalog_format"]) is not str or not value["catalog_format"]:
        _fail(where, "catalog_format must be a non-empty string.")
    if type(value["catalog_digest"]) is not str or not _DIGEST.fullmatch(value["catalog_digest"]):
        _fail(where, "catalog_digest must be a lowercase SHA-256 digest.")
    operations = value["operations"]
    if type(operations) is not list or len(operations) > MAX_DISCOVERY_OPERATIONS:
        _fail(where, "operations must be a bounded array.")
    names: list[str] = []
    for item in operations:
        if type(item) is not dict:
            _fail(where, "each operation discovery entry must be an object.")
        required = {"name", "domain", "inputs", "input_types", "output", "deterministic"}
        allowed = required | {"experiment_kind"}
        if not required.issubset(item):
            _fail(where, "operation entry is missing required signature fields.")
        if not set(item).issubset(allowed):
            _fail(where, "operation entry contains unknown fields.")
        if "experiment_kind" in item and (
            type(item["experiment_kind"]) is not str or not item["experiment_kind"]
        ):
            _fail(where, "experiment_kind must be a non-empty string when present.")
        name = item["name"]
        if type(name) is not str or not name.startswith("core."):
            _fail(where, "operation names must be Core operation identifiers.")
        if type(item["domain"]) is not str or not item["domain"]:
            _fail(where, "operation domain must be a non-empty string.")
        if type(item["inputs"]) is not list or not all(type(x) is str for x in item["inputs"]):
            _fail(where, "operation inputs must be an array of names.")
        if type(item["input_types"]) is not list or not all(type(x) is str for x in item["input_types"]):
            _fail(where, "operation input_types must be an array of types.")
        if len(item["inputs"]) != len(item["input_types"]):
            _fail(where, "operation input names and types must have equal lengths.")
        if type(item["output"]) is not str or type(item["deterministic"]) is not bool:
            _fail(where, "operation output/deterministic fields have invalid types.")
        names.append(name)
    if names != sorted(set(names)):
        _fail(where, "operation names must be unique and sorted.")
    payload = {key: value[key] for key in _DISCOVERY_FIELDS if key != "digest"}
    if type(value["digest"]) is not str or not _DIGEST.fullmatch(value["digest"]):
        _fail(where, "operation discovery digest must be a lowercase SHA-256 digest.")
    if _digest(payload, where) != value["digest"]:
        _fail(where, "operation discovery digest does not match its contents.")
    return value


def build_capability_manifest() -> dict[str, Any]:
    """Build NOVA's public protocol/capability description; no grants are issued."""
    authorities = sorted({effect["requires"] for effect in OP_EFFECTS.values()})
    payload = {
        "format": AGENT_MANIFEST_FORMAT,
        "protocol_versions": list(SUPPORTED_PROTOCOL_VERSIONS),
        "operation_discovery": operation_discovery(),
        "required_authorities": authorities,
        "limits": {
            "max_envelope_bytes": MAX_AGENT_MESSAGE_BYTES,
            "max_payload_depth": MAX_AGENT_PAYLOAD_DEPTH,
            "max_json_nodes": MAX_AGENT_JSON_NODES,
        },
    }
    return {**payload, "digest": _digest(payload, "agent capability manifest")}


def validate_capability_manifest(value: Any) -> dict[str, Any]:
    """Validate a remote capability manifest without treating declarations as grants."""
    where = "agent capability manifest"
    if type(value) is not dict or set(value) != _MANIFEST_FIELDS:
        _fail(where, "manifest must contain exactly the declared fields.")
    if value["format"] != AGENT_MANIFEST_FORMAT:
        _fail(where, "unsupported capability manifest format.", unsupported=True)
    _validate_version_list(value["protocol_versions"], where)
    _validate_operation_discovery(value["operation_discovery"], where)
    authorities = value["required_authorities"]
    if type(authorities) is not list or not all(
        type(item) is str and _AUTHORITY.fullmatch(item) for item in authorities
    ):
        _fail(where, "required_authorities must contain authority identifiers.")
    if authorities != sorted(set(authorities)):
        _fail(where, "required_authorities must be unique and sorted.")
    limits = value["limits"]
    expected_limits = {"max_envelope_bytes", "max_payload_depth", "max_json_nodes"}
    if type(limits) is not dict or set(limits) != expected_limits:
        _fail(where, "limits must contain exactly the declared resource bounds.")
    for key, bound in limits.items():
        if type(bound) is not int or bound <= 0:
            _fail(where, f"limits.{key} must be a positive integer.")
    payload = {key: value[key] for key in _MANIFEST_FIELDS if key != "digest"}
    if type(value["digest"]) is not str or not _DIGEST.fullmatch(value["digest"]):
        _fail(where, "manifest digest must be a lowercase SHA-256 digest.")
    if _digest(payload, where) != value["digest"]:
        _fail(where, "manifest digest does not match its contents.")
    return value


def validate_envelope(value: Any) -> dict[str, Any]:
    """Validate the closed v0.1 agent message envelope."""
    where = "agent envelope"
    if type(value) is not dict or set(value) != _ENVELOPE_FIELDS:
        _fail(where, "envelope must contain exactly the declared fields.")
    if value["format"] != AGENT_ENVELOPE_FORMAT:
        _fail(where, "unsupported agent envelope format.", unsupported=True)
    if value["protocol_version"] not in SUPPORTED_PROTOCOL_VERSIONS:
        _fail(where, "protocol version is not supported.", unsupported=True)
    if type(value["message_id"]) is not str or not _MESSAGE_ID.fullmatch(value["message_id"]):
        _fail(where, "message_id must be a bounded opaque identifier.")
    for key in ("sender", "recipient"):
        if type(value[key]) is not str or not _PEER_ID.fullmatch(value[key]):
            _fail(where, f"{key} must be a bounded peer identifier.")
    if type(value["kind"]) is not str or value["kind"] not in MESSAGE_KINDS:
        _fail(where, "message kind is not supported.", unsupported=True)
    if type(value["payload"]) is not dict:
        _fail(where, "payload must be a JSON object.")
    _validate_json_tree(value, where)
    requirements = value["capability_requirements"]
    if type(requirements) is not list or not all(
        type(item) is str and _AUTHORITY.fullmatch(item) for item in requirements
    ):
        _fail(where, "capability_requirements must contain authority identifiers.")
    if requirements != sorted(set(requirements)):
        _fail(where, "capability_requirements must be unique and sorted.")
    canonical_json_bytes(value, where)
    return value


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def decode_envelope(data: bytes | str) -> dict[str, Any]:
    """Parse UTF-8 JSON without duplicate keys, token bombs, or oversized messages."""
    where = "agent envelope"
    if type(data) is bytes:
        raw = data
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            _fail(where, "message must be valid UTF-8.")
    elif type(data) is str:
        text = data
        try:
            raw = text.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            _fail(where, "message must contain valid Unicode scalar values.")
    else:
        _fail(where, "message must be UTF-8 bytes or text.")
    if len(raw) > MAX_AGENT_MESSAGE_BYTES:
        _fail(where, f"message exceeds {MAX_AGENT_MESSAGE_BYTES} bytes.")
    preflight_json_tokens(text, where)
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError(f"invalid number {token}")),
        )
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        _fail(where, f"invalid JSON ({type(exc).__name__}).")
    return validate_envelope(parsed)


def encode_envelope(value: Any) -> bytes:
    """Validate and canonically encode an agent envelope."""
    return canonical_json_bytes(validate_envelope(value), "agent envelope")
