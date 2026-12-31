"""Independent adversarial review and multi-model disagreement workflows.

This module implements pure, deterministic review records and panel reports:

- ``nova.agent-review/0.1``: one reviewer's verdict on a target digest with
  structured findings, a canonical SHA-256 body digest, and enforced
  independence (reviewer agent and reviewer model must both differ from the
  author);
- ``nova.agent-review-report/0.1``: deterministic aggregation of a review
  panel with distinct reviewers and distinct models, per-pair agreement,
  verdict/severity counts, quorum, and a fail-closed decision
  (``approved``, ``rejected``, ``needs_resolution``, ``insufficient_reviews``).

Nothing here authenticates reviewers, runs models, or proves a review is
correct. Digests bind canonical bytes only; decisions are workflow rules over
supplied records.
"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

from .agent_protocol import canonical_json_bytes
from .errors import ErrorCategory, ErrorCode, NovaError

REVIEW_FORMAT = "nova.agent-review/0.1"
REPORT_FORMAT = "nova.agent-review-report/0.1"
VERDICTS = ("approve", "reject", "abstain")
FINDING_SEVERITIES = ("blocker", "major", "minor", "info")
BLOCKING_SEVERITIES = frozenset({"blocker", "major"})
DECISIONS = ("approved", "rejected", "needs_resolution", "insufficient_reviews")
MAX_REVIEWS = 32
MAX_FINDINGS = 256
MAX_RATIONALE_CHARS = 4096
MAX_MESSAGE_CHARS = 2048

_IDENTITY_FIELDS = frozenset({"agent", "model"})
_FINDING_FIELDS = frozenset({"id", "severity", "category", "message"})
_REVIEW_FIELDS = frozenset(
    {
        "format",
        "review_id",
        "target_digest",
        "author",
        "reviewer",
        "verdict",
        "findings",
        "rationale",
        "digest",
    }
)

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_AGENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_CATEGORY_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def _fail(where: str, message: str, *, authority: bool = False) -> None:
    if authority:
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


def _validate_identity(value: Any, where: str) -> dict[str, str]:
    if type(value) is not dict or set(value) != _IDENTITY_FIELDS:
        _fail(where, "identity must contain exactly agent and model")
    agent, model = value["agent"], value["model"]
    if type(agent) is not str or not _AGENT_RE.fullmatch(agent):
        _fail(f"{where}.agent", "agent must be a bounded identifier")
    if type(model) is not str or not _MODEL_RE.fullmatch(model):
        _fail(f"{where}.model", "model must be a bounded model identifier")
    return {"agent": agent, "model": model}


def _validate_digest(value: Any, where: str) -> str:
    if type(value) is not str or not _DIGEST_RE.fullmatch(value):
        _fail(where, "expected a lowercase 64-hex SHA-256 digest")
    return value


def _validate_id(value: Any, where: str) -> str:
    if type(value) is not str or not _ID_RE.fullmatch(value):
        _fail(where, "expected a bounded identifier")
    return value


def _validate_findings(
    findings: Any,
    where: str = "findings",
    *,
    require_sorted: bool = True,
) -> list[dict[str, str]]:
    if type(findings) is not list or len(findings) > MAX_FINDINGS:
        _fail(where, f"findings must be a list of at most {MAX_FINDINGS} items")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(findings):
        item_where = f"{where}[{index}]"
        if type(item) is not dict or set(item) != _FINDING_FIELDS:
            _fail(item_where, "finding must contain exactly id, severity, category, message")
        finding_id = _validate_id(item["id"], f"{item_where}.id")
        if finding_id in seen:
            _fail(f"{item_where}.id", "duplicate finding id")
        seen.add(finding_id)
        severity = item["severity"]
        if type(severity) is not str or severity not in FINDING_SEVERITIES:
            _fail(f"{item_where}.severity", f"severity must be one of {list(FINDING_SEVERITIES)!r}")
        category = item["category"]
        if type(category) is not str or not _CATEGORY_RE.fullmatch(category):
            _fail(f"{item_where}.category", "category must match ^[a-z][a-z0-9-]{0,31}$")
        message = item["message"]
        if type(message) is not str or not 1 <= len(message) <= MAX_MESSAGE_CHARS:
            _fail(f"{item_where}.message", f"message must be 1..{MAX_MESSAGE_CHARS} characters")
        result.append(
            {"id": finding_id, "severity": severity, "category": category, "message": message}
        )
    ordered = sorted(result, key=lambda finding: finding["id"])
    if require_sorted and result != ordered:
        _fail(where, "findings must be sorted by id")
    return result


def make_review(
    review_id: str,
    *,
    target_digest: str,
    author: dict[str, str],
    reviewer: dict[str, str],
    verdict: str,
    findings: list[dict[str, str]] | tuple[dict[str, str], ...] = (),
    rationale: str,
) -> dict[str, Any]:
    """Build and validate one independent review record with a canonical digest."""
    _validate_id(review_id, "review_id")
    _validate_digest(target_digest, "target_digest")
    author_value = _validate_identity(author, "author")
    reviewer_value = _validate_identity(reviewer, "reviewer")
    if reviewer_value["agent"] == author_value["agent"]:
        _fail("reviewer.agent", "an author cannot review its own change", authority=True)
    if reviewer_value["model"] == author_value["model"]:
        _fail("reviewer.model", "review must use a different model from the author", authority=True)
    if type(findings) not in (list, tuple):
        _fail("findings", "findings must be a list or tuple")
    normalized = _validate_findings(list(findings), require_sorted=False)
    normalized = sorted(normalized, key=lambda finding: finding["id"])
    _validate_verdict_findings(verdict, normalized)
    body = {
        "format": REVIEW_FORMAT,
        "review_id": review_id,
        "target_digest": target_digest,
        "author": author_value,
        "reviewer": reviewer_value,
        "verdict": verdict,
        "findings": normalized,
        "rationale": _validate_rationale(rationale),
    }
    digest = hashlib.sha256(canonical_json_bytes(body, "agent review body")).hexdigest()
    return validate_review({**body, "digest": digest})


def _validate_rationale(value: Any) -> str:
    if type(value) is not str or not 1 <= len(value) <= MAX_RATIONALE_CHARS:
        _fail("rationale", f"rationale must be 1..{MAX_RATIONALE_CHARS} characters")
    return value


def _validate_verdict_findings(verdict: Any, findings: list[dict[str, str]]) -> None:
    if type(verdict) is not str or verdict not in VERDICTS:
        _fail("verdict", f"verdict must be one of {list(VERDICTS)!r}")
    blocking = [item for item in findings if item["severity"] in BLOCKING_SEVERITIES]
    if verdict == "approve" and blocking:
        _fail("verdict", "approve requires no blocker or major findings")
    if verdict == "reject" and not blocking:
        _fail("verdict", "reject requires at least one blocker or major finding")
    if verdict == "abstain" and blocking:
        _fail("verdict", "abstain cannot carry blocker or major findings; use reject")


def validate_review(value: Any) -> dict[str, Any]:
    """Validate a closed review record and its digest; return a deep copy."""
    if type(value) is not dict:
        _fail("review", "review must be a JSON object")
    keys = set(value)
    if keys != _REVIEW_FIELDS:
        missing = sorted(_REVIEW_FIELDS - keys)
        extra = sorted(keys - _REVIEW_FIELDS)
        _fail("review", f"review fields mismatch; missing={missing!r} extra={extra!r}")
    if value["format"] != REVIEW_FORMAT:
        _fail("review.format", f"unsupported review format {value['format']!r}")
    _validate_id(value["review_id"], "review.review_id")
    _validate_digest(value["target_digest"], "review.target_digest")
    author = _validate_identity(value["author"], "review.author")
    reviewer = _validate_identity(value["reviewer"], "review.reviewer")
    if reviewer["agent"] == author["agent"]:
        _fail("review.reviewer.agent", "an author cannot review its own change", authority=True)
    if reviewer["model"] == author["model"]:
        _fail("review.reviewer.model", "review must use a different model from the author", authority=True)
    findings = _validate_findings(value["findings"])
    _validate_verdict_findings(value["verdict"], findings)
    _validate_rationale(value["rationale"])
    digest = _validate_digest(value["digest"], "review.digest")
    body = {key: value[key] for key in value if key != "digest"}
    expected = hashlib.sha256(canonical_json_bytes(body, "agent review body")).hexdigest()
    if digest != expected:
        _fail("review.digest", "review digest does not match the canonical body")
    return copy.deepcopy(value)


def build_review_report(
    reviews: Any,
    *,
    target_digest: str,
    min_reviewers: int = 2,
) -> dict[str, Any]:
    """Aggregate independent reviews into a deterministic disagreement report.

    Panel rules: every review validates, targets ``target_digest``, has a
    unique ``review_id``, and no two reviews share a reviewer agent or model.
    The decision fails closed: approval requires quorum and every verdict to be
    ``approve``; any ``reject`` with quorum rejects; mixed or abstaining panels
    need resolution; fewer than ``min_reviewers`` is insufficient.
    """
    _validate_digest(target_digest, "target_digest")
    if type(min_reviewers) is not int or not 1 <= min_reviewers <= MAX_REVIEWS:
        _fail("min_reviewers", f"min_reviewers must be an integer in 1..{MAX_REVIEWS}")
    if type(reviews) is not list:
        _fail("reviews", "reviews must be a list")
    if len(reviews) > MAX_REVIEWS:
        _fail("reviews", f"at most {MAX_REVIEWS} reviews are supported")
    validated: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_agents: set[str] = set()
    seen_models: set[str] = set()
    for index, item in enumerate(reviews):
        review = validate_review(item)
        if review["target_digest"] != target_digest:
            _fail(f"reviews[{index}].target_digest", "review targets a different digest", authority=True)
        if review["review_id"] in seen_ids:
            _fail(f"reviews[{index}].review_id", "duplicate review_id in panel", authority=True)
        if review["reviewer"]["agent"] in seen_agents:
            _fail(f"reviews[{index}].reviewer.agent", "a reviewer agent may appear only once in a panel", authority=True)
        if review["reviewer"]["model"] in seen_models:
            _fail(
                f"reviews[{index}].reviewer.model",
                "panel reviews must use distinct models for multi-model disagreement",
                authority=True,
            )
        seen_ids.add(review["review_id"])
        seen_agents.add(review["reviewer"]["agent"])
        seen_models.add(review["reviewer"]["model"])
        validated.append(review)
    validated.sort(key=lambda review: (review["reviewer"]["agent"], review["reviewer"]["model"]))
    verdict_counts = {verdict: 0 for verdict in VERDICTS}
    severity_counts = {severity: 0 for severity in FINDING_SEVERITIES}
    for review in validated:
        verdict_counts[review["verdict"]] += 1
        for finding in review["findings"]:
            severity_counts[finding["severity"]] += 1
    pairs = []
    for left_index, left in enumerate(validated):
        for right in validated[left_index + 1:]:
            pairs.append(
                {
                    "left": left["reviewer"]["agent"],
                    "right": right["reviewer"]["agent"],
                    "agree": left["verdict"] == right["verdict"],
                }
            )
    agreeing = sum(1 for pair in pairs if pair["agree"])
    count = len(validated)
    verdict_set = {review["verdict"] for review in validated}
    if count < min_reviewers:
        decision = "insufficient_reviews"
    elif verdict_counts["reject"] > 0:
        decision = "rejected"
    elif verdict_counts["approve"] == count:
        decision = "approved"
    else:
        decision = "needs_resolution"
    body = {
        "format": REPORT_FORMAT,
        "target_digest": target_digest,
        "min_reviewers": min_reviewers,
        "review_count": count,
        "quorum_met": count >= min_reviewers,
        "decision": decision,
        "verdict_counts": verdict_counts,
        "severity_counts": severity_counts,
        "unanimous": count > 0 and len(verdict_set) == 1,
        "disagreement": len(verdict_set) > 1,
        "models": sorted(seen_models),
        "model_count": len(seen_models),
        "cross_model": len(seen_models) >= 2,
        "pairs": pairs,
        "agreeing_pairs": agreeing,
        "disagreeing_pairs": len(pairs) - agreeing,
        "reviews": [
            {
                "review_id": review["review_id"],
                "reviewer": review["reviewer"],
                "verdict": review["verdict"],
                "finding_count": len(review["findings"]),
                "digest": review["digest"],
            }
            for review in validated
        ],
        "authenticated": False,
        "formal_proof": False,
    }
    digest = hashlib.sha256(canonical_json_bytes(body, "agent review report body")).hexdigest()
    return {**body, "digest": digest}


def review_summary() -> dict[str, Any]:
    """Return a small machine-readable summary of the review contract."""
    return {
        "review_format": REVIEW_FORMAT,
        "report_format": REPORT_FORMAT,
        "verdicts": list(VERDICTS),
        "findings": {
            "severities": list(FINDING_SEVERITIES),
            "blocking_severities": sorted(BLOCKING_SEVERITIES),
            "max_per_review": MAX_FINDINGS,
        },
        "decisions": list(DECISIONS),
        "limits": {
            "max_reviews": MAX_REVIEWS,
            "max_findings": MAX_FINDINGS,
            "max_rationale_chars": MAX_RATIONALE_CHARS,
            "max_message_chars": MAX_MESSAGE_CHARS,
        },
        "non_claims": [
            "reviews and reports are deterministic records over supplied data",
            "agents and models are identifiers, not authenticated identities",
            "digests bind canonical bytes; they are not signatures or proof of correctness",
            "a decision applies workflow rules; it does not verify the review reasoning",
        ],
    }
