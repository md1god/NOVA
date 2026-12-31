"""Agent skills that require code, tests, and evidence (U14-6).

A skill is a closed versioned manifest describing which agent-artifact kinds
an agent must produce and what evidence counts as completion. An evidence
packet bundles already-validated ``nova.agent-artifact/0.1`` artifacts for one
task under one skill. The completion gate fails closed unless the packet:

- matches the skill name/version and the skill's canonical SHA-256 digest;
- contains every required artifact kind (at least one code kind and ``tests``);
- contains at least one evidence kind (``receipt`` or ``proof``);
- has only passing ``tests`` artifacts with zero failed tests and at least
  ``minTestsPassed`` passed tests.

Artifacts and packets bind canonical JSON bytes with SHA-256 digests. Digests
are integrity, not authentication or proof that the work occurred.
"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

from ..agent_artifacts import ARTIFACT_KINDS, MAX_ARTIFACT_BYTES, validate_artifact
from ..agent_protocol import canonical_json_bytes
from ..errors import ErrorCategory, ErrorCode, NovaError

SKILL_FORMAT = "nova.agent-skill/0.1"
PACKET_FORMAT = "nova.agent-evidence-packet/0.1"
EVIDENCE_REPORT_FORMAT = "nova.agent-evidence-report/0.1"

CODE_KINDS = ("core", "patch", "source")
EVIDENCE_KINDS = ("proof", "receipt")
MAX_SKILL_INSTRUCTIONS = 16
MAX_INSTRUCTION_CHARS = 256
MAX_DESCRIPTION_CHARS = 512
MAX_PACKET_ARTIFACTS = 64
MAX_PACKET_SUMMARY_CHARS = 2048

_SKILL_FIELDS = frozenset(
    {
        "format",
        "name",
        "version",
        "description",
        "requiredKinds",
        "evidenceKinds",
        "minTestsPassed",
        "instructions",
    }
)
_PACKET_FIELDS = frozenset(
    {"format", "skill", "skillDigest", "taskId", "artifacts", "summary", "digest"}
)
_SKILL_REF_FIELDS = frozenset({"name", "version"})

_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
_SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_TASK_RE = re.compile(r"^[A-Z][A-Z0-9]*-[0-9]+$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def _fail(where: str, message: str) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.INVALID_INPUT,
        category=ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _validate_digest(value: Any, where: str) -> str:
    if type(value) is not str or not _DIGEST_RE.fullmatch(value):
        _fail(where, "expected a lowercase 64-hex SHA-256 digest")
    return value


def _validate_kind_list(values: Any, where: str, allowed: tuple[str, ...]) -> list[str]:
    if type(values) is not list or not values or len(values) > len(allowed):
        _fail(where, "expected a non-empty unique list of artifact kinds")
    seen: set[str] = set()
    for index, value in enumerate(values):
        if type(value) is not str or value not in allowed:
            _fail(f"{where}[{index}]", f"kind must be one of {list(allowed)!r}")
        if value in seen:
            _fail(f"{where}[{index}]", "duplicate kind")
        seen.add(value)
    if values != sorted(values):
        _fail(where, "kinds must be sorted")
    return list(values)


def _validate_instructions(value: Any) -> list[str]:
    if type(value) is not list or not 1 <= len(value) <= MAX_SKILL_INSTRUCTIONS:
        _fail("instructions", f"instructions must be a list of 1..{MAX_SKILL_INSTRUCTIONS} strings")
    result: list[str] = []
    for index, item in enumerate(value):
        if type(item) is not str or not 1 <= len(item) <= MAX_INSTRUCTION_CHARS:
            _fail(f"instructions[{index}]", f"instruction must be 1..{MAX_INSTRUCTION_CHARS} characters")
        result.append(item)
    return result


def make_skill(
    name: str,
    version: str,
    description: str,
    required_kinds: list[str] | tuple[str, ...],
    evidence_kinds: list[str] | tuple[str, ...],
    min_tests_passed: int,
    instructions: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Build and validate a closed skill manifest."""
    if type(required_kinds) not in (list, tuple) or type(evidence_kinds) not in (list, tuple):
        _fail("skill", "kind lists must be lists or tuples")
    if type(instructions) not in (list, tuple):
        _fail("instructions", "instructions must be a list or tuple")
    if any(type(item) is not str for item in required_kinds):
        _fail("skill.requiredKinds", "kind entries must be strings")
    if any(type(item) is not str for item in evidence_kinds):
        _fail("skill.evidenceKinds", "kind entries must be strings")
    skill = {
        "format": SKILL_FORMAT,
        "name": name,
        "version": version,
        "description": description,
        "requiredKinds": sorted(set(required_kinds)),
        "evidenceKinds": sorted(set(evidence_kinds)),
        "minTestsPassed": min_tests_passed,
        "instructions": list(instructions),
    }
    return validate_skill(skill)


def validate_skill(value: Any) -> dict[str, Any]:
    """Validate a closed skill manifest and return a defensive deep copy."""
    if type(value) is not dict:
        _fail("skill", "skill must be a JSON object")
    keys = set(value)
    if keys != _SKILL_FIELDS:
        missing = sorted(_SKILL_FIELDS - keys)
        extra = sorted(keys - _SKILL_FIELDS)
        _fail("skill", f"skill fields mismatch; missing={missing!r} extra={extra!r}")
    if value["format"] != SKILL_FORMAT:
        _fail("skill.format", f"unsupported skill format {value['format']!r}")
    name = value["name"]
    if type(name) is not str or not _NAME_RE.fullmatch(name):
        _fail("skill.name", "name must match ^[a-z][a-z0-9-]{0,63}$")
    version = value["version"]
    if type(version) is not str or not _SEMVER_RE.fullmatch(version):
        _fail("skill.version", "version must be semantic major.minor.patch")
    description = value["description"]
    if type(description) is not str or not 1 <= len(description) <= MAX_DESCRIPTION_CHARS:
        _fail("skill.description", f"description must be 1..{MAX_DESCRIPTION_CHARS} characters")
    required = _validate_kind_list(value["requiredKinds"], "skill.requiredKinds", ARTIFACT_KINDS)
    if "tests" not in required:
        _fail("skill.requiredKinds", "requiredKinds must include 'tests'")
    if not any(kind in CODE_KINDS for kind in required):
        _fail("skill.requiredKinds", f"requiredKinds must include at least one code kind {list(CODE_KINDS)!r}")
    _validate_kind_list(value["evidenceKinds"], "skill.evidenceKinds", EVIDENCE_KINDS)
    minimum = value["minTestsPassed"]
    if type(minimum) is not int or not 1 <= minimum <= 1_000_000:
        _fail("skill.minTestsPassed", "minTestsPassed must be an integer in 1..1000000")
    _validate_instructions(value["instructions"])
    return copy.deepcopy(value)


def skill_digest(skill: Any) -> str:
    """Return the SHA-256 digest of a validated skill's canonical JSON."""
    validated = validate_skill(skill)
    return hashlib.sha256(canonical_json_bytes(validated, "agent skill")).hexdigest()


def _builtin(name: str, version: str, description: str, required: list[str], evidence: list[str], minimum: int, instructions: list[str]) -> dict[str, Any]:
    return make_skill(name, version, description, required, evidence, minimum, instructions)


_BUILTIN_SKILLS: dict[str, dict[str, Any]] = {
    "close-task": _builtin(
        "close-task",
        "0.1.0",
        "Close one roadmap task with a patch, passing tests, and receipt or proof evidence.",
        ["patch", "tests"],
        ["proof", "receipt"],
        1,
        [
            "Implement the smallest real change for the task and keep its change note accurate.",
            "Run focused tests and capture a tests artifact with zero failures.",
            "Attach receipt or proof-artifact references as evidence.",
            "Do not mark STATUS: complete without passing tests and evidence.",
        ],
    ),
    "fix-bug": _builtin(
        "fix-bug",
        "0.1.0",
        "Fix a reported defect with a regression test patch and reproducible evidence.",
        ["patch", "tests"],
        ["receipt"],
        1,
        [
            "Reproduce the defect with a failing test before fixing it.",
            "Keep the patch minimal and preserve existing assertions.",
            "Capture the passing regression run and a replay receipt.",
        ],
    ),
    "add-feature": _builtin(
        "add-feature",
        "0.1.0",
        "Add a language/runtime feature with source, Core graph, passing tests, and evidence.",
        ["core", "source", "tests"],
        ["proof", "receipt"],
        1,
        [
            "Update the source and Core graph together and document any unsupported boundary.",
            "Add focused tests plus conformance checks where a contract exists.",
            "Record receipt or proof evidence and list known limits.",
        ],
    ),
}


def builtin_skill_names() -> list[str]:
    return sorted(_BUILTIN_SKILLS)


def builtin_skill(name: Any) -> dict[str, Any]:
    if type(name) is not str or name not in _BUILTIN_SKILLS:
        _fail("skill name", f"unknown built-in skill; expected one of {sorted(_BUILTIN_SKILLS)!r}")
    return copy.deepcopy(_BUILTIN_SKILLS[name])


def _artifact_sort_key(artifact: dict[str, Any]) -> tuple[str, str]:
    return (artifact["kind"], artifact["artifactId"])


def make_evidence_packet(
    skill: dict[str, Any],
    task_id: str,
    artifacts: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    summary: str,
) -> dict[str, Any]:
    """Build a packet of validated agent artifacts bound to one skill and task."""
    validated_skill = validate_skill(skill)
    if type(task_id) is not str or not _TASK_RE.fullmatch(task_id):
        _fail("taskId", "taskId must match ^[A-Z][A-Z0-9]*-[0-9]+$")
    if type(artifacts) not in (list, tuple) or not 1 <= len(artifacts) <= MAX_PACKET_ARTIFACTS:
        _fail("artifacts", f"artifacts must be a list of 1..{MAX_PACKET_ARTIFACTS} validated artifacts")
    if type(summary) is not str or not 1 <= len(summary) <= MAX_PACKET_SUMMARY_CHARS:
        _fail("summary", f"summary must be 1..{MAX_PACKET_SUMMARY_CHARS} characters")
    validated_artifacts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, artifact in enumerate(artifacts):
        validated = validate_artifact(artifact)
        key = _artifact_sort_key(validated)
        if key in seen:
            _fail(f"artifacts[{index}]", "duplicate artifact kind/artifactId in packet")
        seen.add(key)
        if len(canonical_json_bytes(validated, "packet artifact")) > MAX_ARTIFACT_BYTES:
            _fail(f"artifacts[{index}]", "artifact exceeds the packet artifact budget")
        validated_artifacts.append(validated)
    validated_artifacts.sort(key=_artifact_sort_key)
    body = {
        "format": PACKET_FORMAT,
        "skill": {"name": validated_skill["name"], "version": validated_skill["version"]},
        "skillDigest": skill_digest(validated_skill),
        "taskId": task_id,
        "artifacts": validated_artifacts,
        "summary": summary,
    }
    digest = hashlib.sha256(canonical_json_bytes(body, "agent evidence packet body")).hexdigest()
    return validate_packet({**body, "digest": digest})


def validate_packet(value: Any) -> dict[str, Any]:
    """Validate a closed evidence packet and its digest; return a deep copy."""
    if type(value) is not dict:
        _fail("packet", "packet must be a JSON object")
    keys = set(value)
    if keys != _PACKET_FIELDS:
        missing = sorted(_PACKET_FIELDS - keys)
        extra = sorted(keys - _PACKET_FIELDS)
        _fail("packet", f"packet fields mismatch; missing={missing!r} extra={extra!r}")
    if value["format"] != PACKET_FORMAT:
        _fail("packet.format", f"unsupported packet format {value['format']!r}")
    skill_ref = value["skill"]
    if type(skill_ref) is not dict or set(skill_ref) != _SKILL_REF_FIELDS:
        _fail("packet.skill", "skill reference must contain exactly name and version")
    if type(skill_ref["name"]) is not str or not _NAME_RE.fullmatch(skill_ref["name"]):
        _fail("packet.skill.name", "skill name must be a bounded identifier")
    if type(skill_ref["version"]) is not str or not _SEMVER_RE.fullmatch(skill_ref["version"]):
        _fail("packet.skill.version", "skill version must be semantic major.minor.patch")
    _validate_digest(value["skillDigest"], "packet.skillDigest")
    task_id = value["taskId"]
    if type(task_id) is not str or not _TASK_RE.fullmatch(task_id):
        _fail("packet.taskId", "taskId must match ^[A-Z][A-Z0-9]*-[0-9]+$")
    artifacts = value["artifacts"]
    if type(artifacts) is not list or not 1 <= len(artifacts) <= MAX_PACKET_ARTIFACTS:
        _fail("packet.artifacts", f"artifacts must be a list of 1..{MAX_PACKET_ARTIFACTS} artifacts")
    validated_artifacts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(artifacts):
        validated = validate_artifact(item)
        key = _artifact_sort_key(validated)
        if key in seen:
            _fail(f"packet.artifacts[{index}]", "duplicate artifact kind/artifactId in packet")
        seen.add(key)
        validated_artifacts.append(validated)
    if artifacts != sorted(artifacts, key=lambda item: (item["kind"], item["artifactId"])):
        _fail("packet.artifacts", "artifacts must be sorted by kind and artifactId")
    summary = value["summary"]
    if type(summary) is not str or not 1 <= len(summary) <= MAX_PACKET_SUMMARY_CHARS:
        _fail("packet.summary", f"summary must be 1..{MAX_PACKET_SUMMARY_CHARS} characters")
    digest = _validate_digest(value["digest"], "packet.digest")
    body = {key: value[key] for key in value if key != "digest"}
    expected = hashlib.sha256(canonical_json_bytes(body, "agent evidence packet body")).hexdigest()
    if digest != expected:
        _fail("packet.digest", "packet digest does not match the canonical body")
    return copy.deepcopy(value)


def check_evidence_packet(packet: Any, skill: Any) -> dict[str, Any]:
    """Run the completion gate and return an evidence report, or raise fail-closed.

    Raises ``NovaError`` with ``code=nova.execution.precondition_failed`` and
    ``payload['violations']`` listing every unmet requirement.
    """
    validated_skill = validate_skill(skill)
    validated_packet = validate_packet(packet)
    expected_ref = {"name": validated_skill["name"], "version": validated_skill["version"]}
    expected_digest = skill_digest(validated_skill)
    violations: list[str] = []
    if validated_packet["skill"] != expected_ref:
        violations.append(
            "skill name/version mismatch: packet names "
            f"{validated_packet['skill']['name']}@{validated_packet['skill']['version']}, "
            f"expected {validated_skill['name']}@{validated_skill['version']}"
        )
    if validated_packet["skillDigest"] != expected_digest:
        violations.append("skillDigest does not match the supplied skill")
    kinds: dict[str, int] = {}
    for artifact in validated_packet["artifacts"]:
        kinds[artifact["kind"]] = kinds.get(artifact["kind"], 0) + 1
    for kind in validated_skill["requiredKinds"]:
        if kinds.get(kind, 0) < 1:
            violations.append(f"missing required artifact kind {kind!r}")
    present_evidence = [kind for kind in validated_skill["evidenceKinds"] if kinds.get(kind, 0) >= 1]
    if not present_evidence:
        violations.append(
            f"missing evidence artifact kind in {validated_skill['evidenceKinds']!r}"
        )
    tests_artifacts = [a for a in validated_packet["artifacts"] if a["kind"] == "tests"]
    max_passed = 0
    for artifact in tests_artifacts:
        payload = artifact["payload"]
        counts = payload["counts"]
        if payload["status"] != "passed":
            violations.append(
                f"tests artifact {artifact['artifactId']!r} is not passed (status={payload['status']!r})"
            )
        if counts["failed"] != 0:
            violations.append(
                f"tests artifact {artifact['artifactId']!r} reports {counts['failed']} failed test(s)"
            )
        if payload["status"] == "passed" and counts["failed"] == 0:
            max_passed = max(max_passed, counts["passed"])
    if not tests_artifacts:
        violations.append("no tests artifact present")
    elif max_passed < validated_skill["minTestsPassed"]:
        violations.append(
            f"tests passed count {max_passed} is below minTestsPassed {validated_skill['minTestsPassed']}"
        )
    if violations:
        raise NovaError(
            f"evidence gate failed with {len(violations)} violation(s)",
            code=ErrorCode.PRECONDITION_FAILED,
            category=ErrorCategory.EXECUTION,
            payload={"violations": violations},
        )
    body = {
        "format": EVIDENCE_REPORT_FORMAT,
        "skill": expected_ref,
        "skillDigest": expected_digest,
        "taskId": validated_packet["taskId"],
        "packetDigest": validated_packet["digest"],
        "artifactCounts": {kind: kinds[kind] for kind in sorted(kinds)},
        "evidenceKindsPresent": present_evidence,
        "testsPassed": max_passed,
        "status": "passed",
        "authenticated": False,
        "formalProof": False,
    }
    digest = hashlib.sha256(canonical_json_bytes(body, "agent evidence report body")).hexdigest()
    return {**body, "digest": digest}


def skills_summary() -> dict[str, Any]:
    """Return a small machine-readable summary of the skill/evidence contract."""
    return {
        "skill_format": SKILL_FORMAT,
        "packet_format": PACKET_FORMAT,
        "report_format": EVIDENCE_REPORT_FORMAT,
        "builtin_skills": builtin_skill_names(),
        "code_kinds": list(CODE_KINDS),
        "evidence_kinds": list(EVIDENCE_KINDS),
        "limits": {
            "max_packet_artifacts": MAX_PACKET_ARTIFACTS,
            "max_packet_summary_chars": MAX_PACKET_SUMMARY_CHARS,
            "max_skill_instructions": MAX_SKILL_INSTRUCTIONS,
            "max_instruction_chars": MAX_INSTRUCTION_CHARS,
        },
        "non_claims": [
            "packets reference artifacts by validated digest only; referenced content is not re-verified",
            "digests are integrity, not authentication or authorship",
            "a passing gate applies declared workflow checks; it is not proof the task is correct",
            "proof artifacts are references/status markers, not checked proofs",
        ],
    }
