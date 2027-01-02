"""Agent roles, scoped permissions, branch isolation, and auditable handoffs.

This module provides coordination metadata for multi-agent NOVA work:

- a closed set of roles with maximum action sets;
- scoped grants bound to one agent, one task, one isolated branch, explicit
  actions, and explicit repository path scopes;
- branch naming and isolation checks (agents never work on ``main``);
- versioned ``nova.agent-handoff/0.1`` records with a SHA-256 digest over the
  canonical body, plus a hash-chained ``HandoffLog`` and verifier.

It does not authenticate agents, sign records, enforce GitHub/git permissions,
or inspect a real repository diff. Digests and the chain are tamper-evident
only relative to an externally anchored root digest; anyone who can rewrite the
entire log can recompute the chain. A valid handoff is coordination evidence,
not a proof that the described work occurred.
"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

from ..agent_protocol import canonical_json_bytes
from ..errors import ErrorCategory, ErrorCode, NovaError

GRANT_FORMAT = "nova.agent-grant/0.1"
HANDOFF_FORMAT = "nova.agent-handoff/0.1"
HANDOFF_REPORT_FORMAT = "nova.agent-handoff-report/0.1"
MAX_SUMMARY_CHARS = 4096
MAX_LIST_ITEMS = 1024

ROLE_ACTIONS: dict[str, frozenset[str]] = {
    "observer": frozenset({"read"}),
    "planner": frozenset({"read", "propose", "handoff"}),
    "implementer": frozenset({"read", "propose", "write", "test", "handoff"}),
    "reviewer": frozenset({"read", "review", "handoff"}),
    "integrator": frozenset({"read", "review", "integrate", "handoff"}),
}

HANDOFF_TRANSITIONS: dict[str, frozenset[str]] = {
    "observer": frozenset(),
    "planner": frozenset({"implementer"}),
    "implementer": frozenset({"reviewer", "planner"}),
    "reviewer": frozenset({"integrator", "implementer"}),
    "integrator": frozenset({"planner"}),
}

PROTECTED_WRITE_PREFIXES = ("spec/", "docs/spec/", ".github/")
PROTECTED_BRANCHES = frozenset({"main", "master"})
PROTECTED_BRANCH_PREFIXES = ("release/",)

PATH_ACTIONS = frozenset({"read", "write", "test"})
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

_AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
_TASK_RE = re.compile(r"^[A-Z][A-Z0-9]*-[0-9]+$")
_BRANCH_RE = re.compile(r"^agent/([a-z0-9][a-z0-9-]{0,31})/([A-Z][A-Z0-9]*-[0-9]+)$")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_PATH_RE = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
_PATH_ENTRY_RE = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*/?$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")

_GRANT_FIELDS = frozenset(
    {"format", "agent", "role", "task_id", "branch", "actions", "allowed_paths"}
)
_PARTY_FIELDS = frozenset({"agent", "role"})
_HANDOFF_FIELDS = frozenset(
    {
        "format",
        "handoff_id",
        "sequence",
        "task_id",
        "from",
        "to",
        "from_branch",
        "to_branch",
        "base_commit",
        "head_commit",
        "changed_paths",
        "artifacts",
        "summary",
        "previous_digest",
        "digest",
    }
)
_ARTIFACT_REF_FIELDS = frozenset({"kind", "digest"})


def _fail(
    where: str,
    message: str,
    *,
    authority: bool = False,
    missing: bool = False,
) -> None:
    if missing:
        code = ErrorCode.CAPABILITY_MISSING
        category = ErrorCategory.CAPABILITY
    elif authority:
        code = ErrorCode.CAPABILITY_AUTHORITY
        category = ErrorCategory.CAPABILITY
    else:
        code = ErrorCode.INVALID_INPUT
        category = ErrorCategory.VALIDATION
    raise NovaError(
        f"{where}: {message}",
        code=code,
        category=category,
        payload={"where": where},
    )


def _validate_agent(value: Any, where: str) -> str:
    if type(value) is not str or not _AGENT_RE.fullmatch(value):
        _fail(where, "agent must match ^[a-z0-9][a-z0-9-]{0,31}$")
    return value


def _validate_task_id(value: Any, where: str) -> str:
    if type(value) is not str or len(value) > 64 or not _TASK_RE.fullmatch(value):
        _fail(where, "task_id must match ^[A-Z][A-Z0-9]*-[0-9]+$")
    return value


def _validate_role(value: Any, where: str) -> str:
    if type(value) is not str or value not in ROLE_ACTIONS:
        _fail(where, f"role must be one of {sorted(ROLE_ACTIONS)!r}")
    return value


def _validate_relative_path(value: Any, where: str) -> str:
    if type(value) is not str or not value or len(value) > 1024:
        _fail(where, "path must be a bounded non-empty relative path")
    if value.startswith("/") or "\\" in value:
        _fail(where, "path must be relative POSIX style")
    if not _PATH_RE.fullmatch(value):
        _fail(where, "path contains unsupported characters")
    for segment in value.split("/"):
        if segment in {"", ".", ".."}:
            _fail(where, "path must not contain empty, '.' or '..' segments")
    return value


def _validate_path_entry(value: Any, where: str) -> str:
    if type(value) is not str or not value or len(value) > 1025:
        _fail(where, "allowed path entry must be a bounded non-empty string")
    if value.startswith("/") or "\\" in value:
        _fail(where, "allowed path entry must be relative POSIX style")
    if not _PATH_ENTRY_RE.fullmatch(value):
        _fail(where, "allowed path entry contains unsupported characters")
    trimmed = value.rstrip("/")
    for segment in trimmed.split("/"):
        if segment in {"", ".", ".."}:
            _fail(where, "allowed path entry must not contain empty, '.' or '..' segments")
    return value


def _is_protected_path(path: str) -> bool:
    lower = path.lower()
    return any(lower == prefix.rstrip("/") or lower.startswith(prefix) for prefix in PROTECTED_WRITE_PREFIXES)


def _entry_is_protected(entry: str) -> bool:
    trimmed = entry.rstrip("/").lower()
    return any(
        trimmed == prefix.rstrip("/") or trimmed.startswith(prefix)
        for prefix in PROTECTED_WRITE_PREFIXES
    )


def _path_matches(path: str, entry: str) -> bool:
    if entry.endswith("/"):
        return path.startswith(entry)
    return path == entry


def _is_protected_branch(branch: str) -> bool:
    return branch in PROTECTED_BRANCHES or branch.startswith(PROTECTED_BRANCH_PREFIXES)


def list_roles() -> list[str]:
    return sorted(ROLE_ACTIONS)


def role_actions(role: Any) -> frozenset[str]:
    _validate_role(role, "role")
    return ROLE_ACTIONS[role]


def handoff_transitions(role: Any) -> frozenset[str]:
    _validate_role(role, "role")
    return HANDOFF_TRANSITIONS[role]


def task_branch(agent: Any, task_id: Any) -> str:
    """Return the single isolated branch name for an agent working on a task."""
    _validate_agent(agent, "agent")
    _validate_task_id(task_id, "task_id")
    return f"agent/{agent}/{task_id}"


def is_protected_branch(branch: Any) -> bool:
    if type(branch) is not str:
        _fail("branch", "branch must be a string")
    return _is_protected_branch(branch)


def validate_branch(
    branch: Any,
    *,
    agent: Any = None,
    task_id: Any = None,
) -> str:
    """Validate an isolated agent branch name, optionally for a given agent/task."""
    if type(branch) is not str or len(branch) > 200:
        _fail("branch", "branch must be a bounded string")
    if _is_protected_branch(branch):
        _fail("branch", f"protected branch {branch!r} cannot be an agent workspace", authority=True)
    match = _BRANCH_RE.fullmatch(branch)
    if match is None:
        _fail("branch", "branch must match agent/<agent>/<task-id>")
    if agent is not None and match.group(1) != _validate_agent(agent, "agent"):
        _fail("branch", "branch agent segment does not match the assigned agent", authority=True)
    if task_id is not None and match.group(2) != _validate_task_id(task_id, "task_id"):
        _fail("branch", "branch task segment does not match the assigned task", authority=True)
    return branch


def make_grant(
    agent: str,
    role: str,
    task_id: str,
    actions: list[str] | tuple[str, ...] | None = None,
    allowed_paths: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Build a validated scoped grant bound to one agent, task, and branch."""
    _validate_agent(agent, "agent")
    _validate_role(role, "role")
    _validate_task_id(task_id, "task_id")
    action_values = sorted(set(ROLE_ACTIONS[role] if actions is None else actions))
    path_values = list(allowed_paths) if allowed_paths is not None else []
    grant = {
        "format": GRANT_FORMAT,
        "agent": agent,
        "role": role,
        "task_id": task_id,
        "branch": task_branch(agent, task_id),
        "actions": action_values,
        "allowed_paths": path_values,
    }
    return validate_grant(grant)


def validate_grant(value: Any) -> dict[str, Any]:
    """Validate a closed grant object and return a defensive deep copy."""
    if type(value) is not dict:
        _fail("grant", "grant must be a JSON object")
    keys = set(value)
    if keys != _GRANT_FIELDS:
        missing = sorted(_GRANT_FIELDS - keys)
        extra = sorted(keys - _GRANT_FIELDS)
        _fail("grant", f"grant fields mismatch; missing={missing!r} extra={extra!r}")
    if value["format"] != GRANT_FORMAT:
        _fail("grant.format", f"unsupported grant format {value['format']!r}")
    agent = _validate_agent(value["agent"], "grant.agent")
    role = _validate_role(value["role"], "grant.role")
    task_id = _validate_task_id(value["task_id"], "grant.task_id")
    expected_branch = task_branch(agent, task_id)
    if type(value["branch"]) is not str:
        _fail("grant.branch", "grant branch must be a string")
    validate_branch(value["branch"], agent=agent, task_id=task_id)
    if value["branch"] != expected_branch:
        _fail("grant.branch", "grant branch is not the isolated branch for this agent and task", authority=True)
    actions = value["actions"]
    if type(actions) is not list or not actions:
        _fail("grant.actions", "actions must be a non-empty list")
    if len(actions) > len(ROLE_ACTIONS[role]):
        _fail("grant.actions", "actions list exceeds the role action set")
    seen_actions: set[str] = set()
    for index, action in enumerate(actions):
        if type(action) is not str or action not in ROLE_ACTIONS[role]:
            _fail(f"grant.actions[{index}]", f"action is not allowed for role {role!r}")
        if action in seen_actions:
            _fail(f"grant.actions[{index}]", "duplicate action")
        seen_actions.add(action)
    if actions != sorted(actions):
        _fail("grant.actions", "actions must be sorted")
    entries = value["allowed_paths"]
    if type(entries) is not list or not entries:
        _fail("grant.allowed_paths", "allowed_paths must be a non-empty list")
    if len(entries) > MAX_LIST_ITEMS:
        _fail("grant.allowed_paths", "allowed_paths has too many entries")
    seen_paths: set[str] = set()
    for index, entry in enumerate(entries):
        _validate_path_entry(entry, f"grant.allowed_paths[{index}]")
        if entry in seen_paths:
            _fail(f"grant.allowed_paths[{index}]", "duplicate allowed path entry")
        seen_paths.add(entry)
    if "write" in seen_actions and all(_entry_is_protected(entry) for entry in entries):
        _fail("grant.allowed_paths", "write grants require at least one non-protected path scope")
    return copy.deepcopy(value)


def authorize(
    grant: Any,
    action: Any,
    path: Any = None,
    *,
    branch: Any = None,
) -> bool:
    """Authorize one action for a validated grant, failing closed otherwise.

    ``branch``, when provided, must be the grant's isolated branch. ``path`` is
    required for read/write/test, optional for propose/review, and ignored for
    actions that do not touch repository paths. Write actions are never
    authorized on protected paths (``spec/``, ``docs/spec/``, ``.github/``).
    """
    validated = validate_grant(grant)
    if type(action) is not str:
        _fail("action", "action must be a string")
    if action not in {name for values in ROLE_ACTIONS.values() for name in values}:
        _fail("action", f"unknown action {action!r}", authority=True)
    role = validated["role"]
    if action not in ROLE_ACTIONS[role] or action not in validated["actions"]:
        _fail("action", f"agent role {role!r} is not granted action {action!r}", missing=True)
    if branch is not None:
        if type(branch) is not str:
            _fail("branch", "branch must be a string")
        if _is_protected_branch(branch):
            _fail("branch", f"protected branch {branch!r} is not writable by agents", authority=True)
        if branch != validated["branch"]:
            _fail("branch", "branch is outside the agent isolation scope", authority=True)
    if path is None:
        if action in PATH_ACTIONS:
            _fail("path", f"action {action!r} requires a repository path")
        return True
    _validate_relative_path(path, "path")
    if action in {"write"} and _is_protected_path(path):
        _fail("path", f"protected path {path!r} cannot be written by agents", authority=True)
    if not any(_path_matches(path, entry) for entry in validated["allowed_paths"]):
        _fail("path", f"path {path!r} is outside the grant scope", authority=True)
    return True


def _validate_commit(value: Any, where: str) -> str:
    if type(value) is not str or not _COMMIT_RE.fullmatch(value):
        _fail(where, "expected a lowercase 40-hex commit id")
    return value


def _validate_digest(value: Any, where: str) -> str:
    if type(value) is not str or not _DIGEST_RE.fullmatch(value):
        _fail(where, "expected a lowercase 64-hex SHA-256 digest")
    return value


def _validate_party(value: Any, where: str) -> dict[str, str]:
    if type(value) is not dict or set(value) != _PARTY_FIELDS:
        _fail(where, "party must contain exactly agent and role")
    return {
        "agent": _validate_agent(value["agent"], f"{where}.agent"),
        "role": _validate_role(value["role"], f"{where}.role"),
    }


def _normalize_artifacts(artifacts: Any, where: str = "artifacts") -> list[dict[str, str]]:
    if type(artifacts) is not list or len(artifacts) > MAX_LIST_ITEMS:
        _fail(where, "artifacts must be a bounded list")
    result: list[dict[str, str]] = []
    for index, item in enumerate(artifacts):
        item_where = f"{where}[{index}]"
        if type(item) is not dict or set(item) != _ARTIFACT_REF_FIELDS:
            _fail(item_where, "artifact reference must contain exactly kind and digest")
        kind = item["kind"]
        if type(kind) is not str or kind not in ARTIFACT_KINDS:
            _fail(f"{item_where}.kind", f"artifact kind must be one of {list(ARTIFACT_KINDS)!r}")
        digest = _validate_digest(item["digest"], f"{item_where}.digest")
        result.append({"kind": kind, "digest": digest})
    return result


def _handoff_body(value: dict[str, Any]) -> dict[str, Any]:
    return {key: value[key] for key in value if key != "digest"}


def _validate_handoff_fields(value: dict[str, Any]) -> None:
    if value["format"] != HANDOFF_FORMAT:
        _fail("handoff.format", f"unsupported handoff format {value['format']!r}")
    handoff_id = value["handoff_id"]
    if type(handoff_id) is not str or not _ID_RE.fullmatch(handoff_id):
        _fail("handoff.handoff_id", "handoff_id must be a bounded identifier")
    sequence = value["sequence"]
    if type(sequence) is not int or not 1 <= sequence <= 1_000_000_000:
        _fail("handoff.sequence", "sequence must be a positive integer")
    task_id = _validate_task_id(value["task_id"], "handoff.task_id")
    sender = _validate_party(value["from"], "handoff.from")
    receiver = _validate_party(value["to"], "handoff.to")
    if sender["agent"] == receiver["agent"]:
        _fail("handoff.to.agent", "sender and receiver must be different agents", authority=True)
    allowed_targets = HANDOFF_TRANSITIONS[sender["role"]]
    if receiver["role"] not in allowed_targets:
        _fail(
            "handoff.to.role",
            f"role transition {sender['role']!r} -> {receiver['role']!r} is not allowed",
            authority=True,
        )
    expected_from = task_branch(sender["agent"], task_id)
    expected_to = task_branch(receiver["agent"], task_id)
    from_branch = value["from_branch"]
    to_branch = value["to_branch"]
    validate_branch(from_branch)
    validate_branch(to_branch)
    if from_branch != expected_from or to_branch != expected_to:
        _fail("handoff.branch", "handoff branches must be the isolated branches for each agent", authority=True)
    if from_branch == to_branch:
        _fail("handoff.branch", "handoff branches must differ", authority=True)
    base_commit = _validate_commit(value["base_commit"], "handoff.base_commit")
    head_commit = _validate_commit(value["head_commit"], "handoff.head_commit")
    changed = value["changed_paths"]
    if type(changed) is not list or len(changed) > MAX_LIST_ITEMS:
        _fail("handoff.changed_paths", "changed_paths must be a bounded list")
    seen: set[str] = set()
    for index, path in enumerate(changed):
        _validate_relative_path(path, f"handoff.changed_paths[{index}]")
        if path in seen:
            _fail(f"handoff.changed_paths[{index}]", "duplicate changed path")
        seen.add(path)
    if changed != sorted(changed):
        _fail("handoff.changed_paths", "changed_paths must be sorted")
    if changed and base_commit == head_commit:
        _fail("handoff.head_commit", "changed paths require head_commit to differ from base_commit")
    artifacts = _normalize_artifacts(value["artifacts"])
    ordered = sorted(artifacts, key=lambda item: (item["kind"], item["digest"]))
    if artifacts != ordered:
        _fail("handoff.artifacts", "artifacts must be sorted by kind and digest")
    pairs = [(item["kind"], item["digest"]) for item in artifacts]
    if len(set(pairs)) != len(pairs):
        _fail("handoff.artifacts", "duplicate artifact reference")
    summary = value["summary"]
    if type(summary) is not str or not 1 <= len(summary) <= MAX_SUMMARY_CHARS:
        _fail("handoff.summary", f"summary must be a string of 1..{MAX_SUMMARY_CHARS} characters")
    previous = value["previous_digest"]
    if sequence == 1:
        if previous is not None:
            _fail("handoff.previous_digest", "sequence 1 handoffs must not name a previous digest")
    else:
        _validate_digest(previous, "handoff.previous_digest")


def _check_scoped_paths(
    sender_grant: dict[str, Any],
    receiver_grant: dict[str, Any],
    task_id: str,
    changed_paths: list[str],
) -> None:
    if sender_grant["task_id"] != task_id or receiver_grant["task_id"] != task_id:
        _fail("handoff.task_id", "both grants must belong to the handoff task", authority=True)
    sender_role = sender_grant["role"]
    for path in changed_paths:
        if _is_protected_path(path):
            _fail("handoff.changed_paths", f"protected path {path!r} cannot be handed off as a change", authority=True)
        if sender_role == "implementer":
            authorize(sender_grant, "write", path)
        elif sender_role in {"reviewer", "integrator"}:
            authorize(sender_grant, "read", path)
        else:
            _fail(
                "handoff.changed_paths",
                f"role {sender_role!r} cannot hand off changed paths",
                authority=True,
            )
        authorize(receiver_grant, "read", path)


def make_handoff(
    sender_grant: Any,
    receiver_grant: Any,
    *,
    handoff_id: str,
    sequence: int,
    base_commit: str,
    head_commit: str,
    changed_paths: list[str] | tuple[str, ...] = (),
    artifacts: list[dict[str, str]] | tuple[dict[str, str], ...] = (),
    summary: str,
    previous_digest: str | None = None,
) -> dict[str, Any]:
    """Build and validate an auditable handoff between two scoped agents."""
    sender = validate_grant(sender_grant)
    receiver = validate_grant(receiver_grant)
    if sender["task_id"] != receiver["task_id"]:
        _fail("handoff.task_id", "sender and receiver grants must belong to the same task", authority=True)
    authorize(sender, "handoff")
    authorize(receiver, "handoff")
    task_id = sender["task_id"]
    if type(changed_paths) not in (list, tuple) or len(changed_paths) > MAX_LIST_ITEMS:
        _fail("changed_paths", "changed_paths must be a bounded list or tuple")
    changed = list(changed_paths)
    for index, path in enumerate(changed):
        _validate_relative_path(path, f"changed_paths[{index}]")
    if len(set(changed)) != len(changed):
        _fail("changed_paths", "duplicate changed path")
    changed = sorted(changed)
    normalized_artifacts = _normalize_artifacts(list(artifacts) if type(artifacts) in (list, tuple) else artifacts)
    normalized_artifacts = sorted(
        normalized_artifacts, key=lambda item: (item["kind"], item["digest"])
    )
    if len({(item["kind"], item["digest"]) for item in normalized_artifacts}) != len(normalized_artifacts):
        _fail("artifacts", "duplicate artifact reference")
    _check_scoped_paths(sender, receiver, task_id, changed)
    body = {
        "format": HANDOFF_FORMAT,
        "handoff_id": handoff_id,
        "sequence": sequence,
        "task_id": task_id,
        "from": {"agent": sender["agent"], "role": sender["role"]},
        "to": {"agent": receiver["agent"], "role": receiver["role"]},
        "from_branch": sender["branch"],
        "to_branch": receiver["branch"],
        "base_commit": base_commit,
        "head_commit": head_commit,
        "changed_paths": changed,
        "artifacts": normalized_artifacts,
        "summary": summary,
        "previous_digest": previous_digest,
    }
    _validate_handoff_fields(body)
    digest = hashlib.sha256(canonical_json_bytes(body, "agent handoff body")).hexdigest()
    handoff = {**body, "digest": digest}
    return validate_handoff(handoff)


def validate_handoff(value: Any) -> dict[str, Any]:
    """Validate a closed handoff record and its digest; return a deep copy."""
    if type(value) is not dict:
        _fail("handoff", "handoff must be a JSON object")
    keys = set(value)
    if keys != _HANDOFF_FIELDS:
        missing = sorted(_HANDOFF_FIELDS - keys)
        extra = sorted(keys - _HANDOFF_FIELDS)
        _fail("handoff", f"handoff fields mismatch; missing={missing!r} extra={extra!r}")
    _validate_handoff_fields(value)
    digest = _validate_digest(value["digest"], "handoff.digest")
    body = _handoff_body(value)
    expected = hashlib.sha256(canonical_json_bytes(body, "agent handoff body")).hexdigest()
    if digest != expected:
        _fail("handoff.digest", "handoff digest does not match the canonical body")
    return copy.deepcopy(value)


def _check_link(previous: dict[str, Any], current: dict[str, Any]) -> None:
    if current["sequence"] != previous["sequence"] + 1:
        _fail("handoff.sequence", "handoff sequence must increase by exactly one", authority=True)
    if current["previous_digest"] != previous["digest"]:
        _fail("handoff.previous_digest", "handoff previous_digest does not match the prior handoff", authority=True)
    if current["task_id"] != previous["task_id"]:
        _fail("handoff.task_id", "handoff chain must stay within one task", authority=True)
    if current["from"]["agent"] != previous["to"]["agent"]:
        _fail("handoff.from.agent", "handoff chain must continue from the previous receiver", authority=True)
    if current["from"]["role"] != previous["to"]["role"]:
        _fail("handoff.from.role", "handoff chain must continue with the previous receiver role", authority=True)
    if current["from_branch"] != previous["to_branch"]:
        _fail("handoff.from_branch", "handoff chain must continue on the previous target branch", authority=True)


def verify_handoff_chain(handoffs: Any) -> dict[str, Any]:
    """Validate a complete handoff chain and return an audit summary.

    The report is tamper-evident only relative to the returned root digest; it
    is not authentication or proof that the described work occurred.
    """
    if type(handoffs) is not list:
        _fail("handoffs", "handoffs must be a list")
    if len(handoffs) > MAX_LIST_ITEMS:
        _fail("handoffs", "handoff chain exceeds the supported length")
    validated: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(handoffs):
        handoff = validate_handoff(item)
        if handoff["handoff_id"] in seen_ids:
            _fail(f"handoffs[{index}].handoff_id", "duplicate handoff_id in chain", authority=True)
        seen_ids.add(handoff["handoff_id"])
        if index == 0:
            if handoff["sequence"] != 1:
                _fail("handoffs[0].sequence", "chain must start at sequence 1", authority=True)
        else:
            _check_link(validated[-1], handoff)
        validated.append(handoff)
    agents = sorted(
        {handoff["from"]["agent"] for handoff in validated}
        | {handoff["to"]["agent"] for handoff in validated}
    )
    return {
        "format": HANDOFF_REPORT_FORMAT,
        "count": len(validated),
        "task_id": validated[0]["task_id"] if validated else None,
        "first_digest": validated[0]["digest"] if validated else None,
        "root_digest": validated[-1]["digest"] if validated else None,
        "agents": agents,
        "chain_valid": True,
        "authenticated": False,
        "formal_proof": False,
    }


class HandoffLog:
    """Append-only in-memory handoff chain with fail-closed link checks."""

    def __init__(self) -> None:
        self._items: list[dict[str, Any]] = []

    def __len__(self) -> int:
        return len(self._items)

    @property
    def root_digest(self) -> str | None:
        return self._items[-1]["digest"] if self._items else None

    @property
    def handoffs(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._items)

    def append(self, handoff: Any) -> str:
        validated = validate_handoff(handoff)
        if self._items:
            _check_link(self._items[-1], validated)
        else:
            if validated["sequence"] != 1:
                _fail("handoff.sequence", "first handoff in a log must have sequence 1", authority=True)
        if any(item["handoff_id"] == validated["handoff_id"] for item in self._items):
            _fail("handoff.handoff_id", "duplicate handoff_id in log", authority=True)
        self._items.append(validated)
        return validated["digest"]

    def verify(self) -> dict[str, Any]:
        return verify_handoff_chain(self._items)

    @classmethod
    def from_handoffs(cls, handoffs: Any) -> "HandoffLog":
        log = cls()
        for handoff in handoffs if type(handoffs) is list else ():
            log.append(handoff)
        if type(handoffs) is not list:
            _fail("handoffs", "handoffs must be a list")
        return log


def governance_summary() -> dict[str, Any]:
    """Return a small machine-readable summary of roles, scopes, and non-claims."""
    return {
        "grant_format": GRANT_FORMAT,
        "handoff_format": HANDOFF_FORMAT,
        "report_format": HANDOFF_REPORT_FORMAT,
        "roles": {
            role: {
                "actions": sorted(ROLE_ACTIONS[role]),
                "handoff_targets": sorted(HANDOFF_TRANSITIONS[role]),
            }
            for role in sorted(ROLE_ACTIONS)
        },
        "protected_write_prefixes": list(PROTECTED_WRITE_PREFIXES),
        "protected_branches": sorted(PROTECTED_BRANCHES),
        "limits": {
            "max_list_items": MAX_LIST_ITEMS,
            "max_summary_chars": MAX_SUMMARY_CHARS,
        },
        "non_claims": [
            "coordination metadata only; does not enforce git or GitHub permissions",
            "digests and chains are not signatures or authentication",
            "chain is tamper-evident only relative to an externally anchored root digest",
            "handoff records describe intended work; they are not proof the work occurred",
        ],
    }
