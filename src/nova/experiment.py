"""Strict validator for preregistered NOVA experiments and findings (experimental).

This module is a schema and consistency validator, not an experiment engine. It does not
execute statistical tests or create findings; it rejects malformed, ambiguous, or p-hacked
documents. A finding is bound to the exact canonical digest of its preregistered experiment,
and corrected p-values must match the declared family correction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from typing import Any

from .errors import NovaError
from .json_limits import preflight_json_tokens

EXPERIMENT_FORMAT = "nova.experiment/0.1"
FINDING_FORMAT = "nova.finding/0.1"
MAX_BYTES = 1024 * 1024
MAX_DEPTH = 32
MAX_DATA_REFERENCES = 1024
MAX_COMPARISONS = 4096
MAX_PERMUTATIONS = 10_000_000
MAX_TEXT = 4000
CORRECTIONS = {"bonferroni", "benjamini-hochberg"}
FINDING_STATUSES = {"unreviewed", "supported", "refuted", "inconclusive"}
_FORBIDDEN = {"__proto__", "prototype", "constructor"}

_EXPERIMENT_KEYS = {"format", "experimentId", "hypothesis", "nullModel",
                    "preregistration", "data", "family"}
_OPTIONAL_EXPERIMENT_KEYS = {"supersedes"}
_FINDING_KEYS = {"format", "experimentId", "experimentDigest", "status", "evidence"}
_DATA_KEYS = {"id", "sha256", "reference"}
_FAMILY_KEYS = {"comparisons", "correction"}
_COMPARISON_KEYS = {"id", "description"}
_NULL_MODEL_KEYS = {"kind", "description"}
_PREREG_KEYS = {"alpha", "test", "permutations", "seed"}
_SUPERSEDES_KEYS = {"experimentId", "reason"}
_EVIDENCE_KEYS = {"testCount", "tests"}
_TEST_KEYS = {"comparison", "pValue", "correctedPValue"}


def _pairs(pairs: list) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise NovaError(f"Duplicate JSON key {key!r}.")
        if key in _FORBIDDEN:
            raise NovaError(f"Forbidden JSON key {key!r}.")
        out[key] = value
    return out


def _number(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise NovaError(f"Non-finite number {text[:32]!r}.")
    return value


def _integer(text: str) -> int:
    value = int(text)
    try:
        finite = math.isfinite(float(value))
    except OverflowError:
        finite = False
    if not finite:
        raise NovaError(f"Non-finite integer {text[:32]!r}.")
    return value


def parse_json(data: bytes) -> Any:
    if len(data) > MAX_BYTES:
        raise NovaError(f"Document exceeds {MAX_BYTES} bytes.")
    try:
        text = data.decode("utf-8")
        preflight_json_tokens(text, "experiment document")
        value = json.loads(text, object_pairs_hook=_pairs,
                           parse_int=_integer, parse_float=_number,
                           parse_constant=_number)
    except NovaError:
        raise
    except (ValueError, RecursionError) as exc:
        raise NovaError(f"Not valid JSON: {type(exc).__name__}.") from None
    _depth(value, "document")
    return value


def _depth(value: Any, where: str) -> None:
    stack = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if depth > MAX_DEPTH:
            raise NovaError(f"{where} is nested deeper than {MAX_DEPTH}.")
        if isinstance(item, (dict, list)):
            children = item.values() if isinstance(item, dict) else item
            stack.extend((child, depth + 1) for child in children)


def _keys(value: Any, required: set, where: str, optional: set | None = None) -> None:
    if not isinstance(value, dict):
        raise NovaError(f"{where} must be an object.")
    optional = optional or set()
    allowed = required | optional
    missing, extra = required - value.keys(), value.keys() - allowed
    if missing or extra:
        raise NovaError(f"{where}: missing fields {sorted(missing)}, unknown fields {sorted(extra)}.")


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise NovaError(f"{where} must be a non-empty string.")
    if len(value) > MAX_TEXT:
        raise NovaError(f"{where} exceeds {MAX_TEXT} characters.")
    return value


def _finite(value: Any, where: str) -> float:
    if type(value) not in (int, float):
        raise NovaError(f"{where} must be a finite number.")
    try:
        number = float(value)
    except OverflowError:
        raise NovaError(f"{where} must be a finite number.") from None
    if not math.isfinite(number):
        raise NovaError(f"{where} must be a finite number.")
    return number


def _probability(value: Any, where: str) -> float:
    number = _finite(value, where)
    if not 0.0 <= number <= 1.0:
        raise NovaError(f"{where} must be between 0 and 1 inclusive.")
    return number


def _integer_in(value: Any, low: int, high: int, where: str) -> int:
    if type(value) is not int or not low <= value <= high:
        raise NovaError(f"{where} must be an integer in [{low}, {high}].")
    return value


def _hex_digest(value: Any, where: str) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise NovaError(f"{where} must be 64 lowercase hexadecimal characters.")
    return value


def canonical_digest(value: Any) -> str:
    """SHA-256 of canonical JSON (sorted keys, compact separators, ASCII, finite only)."""
    try:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False,
                         ensure_ascii=True)
    except (TypeError, ValueError) as exc:
        raise NovaError(f"Value is not canonically serialisable: {exc}") from None
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def _validate_preregistration(value: Any) -> None:
    _keys(value, _PREREG_KEYS, "experiment.preregistration")
    alpha = _finite(value["alpha"], "experiment.preregistration.alpha")
    if not 0.0 < alpha < 1.0:
        raise NovaError("experiment.preregistration.alpha must be strictly between 0 and 1.")
    _text(value["test"], "experiment.preregistration.test")
    _integer_in(value["permutations"], 1, MAX_PERMUTATIONS, "experiment.preregistration.permutations")
    _integer_in(value["seed"], 0, 2**64 - 1, "experiment.preregistration.seed")


def _validate_data(value: Any) -> None:
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_DATA_REFERENCES:
        raise NovaError(f"experiment.data must be a list of 1 through {MAX_DATA_REFERENCES} references.")
    seen: set = set()
    for index, item in enumerate(value):
        where = f"experiment.data[{index}]"
        _keys(item, _DATA_KEYS, where)
        ident = _text(item["id"], f"{where}.id")
        if ident in seen:
            raise NovaError(f"{where}.id is duplicated.")
        seen.add(ident)
        _hex_digest(item["sha256"], f"{where}.sha256")
        _text(item["reference"], f"{where}.reference")


def _validate_family(value: Any) -> None:
    _keys(value, _FAMILY_KEYS, "experiment.family")
    correction = value["correction"]
    if not isinstance(correction, str) or correction not in CORRECTIONS:
        raise NovaError("experiment.family.correction must be 'bonferroni' or 'benjamini-hochberg'.")
    comparisons = value["comparisons"]
    if not isinstance(comparisons, list) or not 1 <= len(comparisons) <= MAX_COMPARISONS:
        raise NovaError(f"experiment.family.comparisons must be a list of 1 through {MAX_COMPARISONS} entries.")
    seen: set = set()
    for index, item in enumerate(comparisons):
        where = f"experiment.family.comparisons[{index}]"
        _keys(item, _COMPARISON_KEYS, where)
        ident = _text(item["id"], f"{where}.id")
        if ident in seen:
            raise NovaError(f"{where}.id is duplicated.")
        seen.add(ident)
        _text(item["description"], f"{where}.description")


def validate_experiment(document: Any) -> dict:
    """Validate one ``nova.experiment/0.1`` document and return it unchanged."""
    _keys(document, _EXPERIMENT_KEYS, "experiment", _OPTIONAL_EXPERIMENT_KEYS)
    if document["format"] != EXPERIMENT_FORMAT:
        raise NovaError(f"experiment.format must be {EXPERIMENT_FORMAT!r}.")
    _text(document["experimentId"], "experiment.experimentId")
    _text(document["hypothesis"], "experiment.hypothesis")
    _keys(document["nullModel"], _NULL_MODEL_KEYS, "experiment.nullModel")
    _text(document["nullModel"]["kind"], "experiment.nullModel.kind")
    _text(document["nullModel"]["description"], "experiment.nullModel.description")
    _validate_preregistration(document["preregistration"])
    _validate_data(document["data"])
    _validate_family(document["family"])
    if "supersedes" in document:
        sup = document["supersedes"]
        _keys(sup, _SUPERSEDES_KEYS, "experiment.supersedes")
        old = _text(sup["experimentId"], "experiment.supersedes.experimentId")
        if old == document["experimentId"]:
            raise NovaError("experiment.supersedes.experimentId must differ from experiment.experimentId.")
        _text(sup["reason"], "experiment.supersedes.reason")
    return document


def _corrected_values(raw: list[float], correction: str) -> list[float]:
    n = len(raw)
    if correction == "bonferroni":
        return [min(1.0, p * n) for p in raw]
    order = sorted(range(n), key=lambda i: raw[i])
    adjusted = [0.0] * n
    running = 1.0
    for rank in range(n, 0, -1):
        index = order[rank - 1]
        running = min(running, min(1.0, raw[index] * n / rank))
        adjusted[index] = running
    return adjusted


def _same_float(left: float, right: float) -> bool:
    return abs(left - right) <= 1e-12 * max(1.0, abs(right))


def _validate_evidence(evidence: Any, experiment: dict | None) -> None:
    _keys(evidence, _EVIDENCE_KEYS, "finding.evidence")
    count = _integer_in(evidence["testCount"], 1, MAX_COMPARISONS, "finding.evidence.testCount")
    tests = evidence["tests"]
    if not isinstance(tests, list) or len(tests) != count:
        raise NovaError("finding.evidence.tests must contain exactly testCount entries.")
    ids: list[str] = []
    raw: list[float] = []
    corrected: list[float] = []
    for index, item in enumerate(tests):
        where = f"finding.evidence.tests[{index}]"
        _keys(item, _TEST_KEYS, where)
        ids.append(_text(item["comparison"], f"{where}.comparison"))
        p = _probability(item["pValue"], f"{where}.pValue")
        q = _probability(item["correctedPValue"], f"{where}.correctedPValue")
        if q < p:
            raise NovaError(f"{where}.correctedPValue must not be smaller than pValue.")
        raw.append(p)
        corrected.append(q)
    if len(set(ids)) != len(ids):
        raise NovaError("finding.evidence tests contain duplicate comparison ids.")
    if experiment is not None:
        expected = [c["id"] for c in experiment["family"]["comparisons"]]
        if count != len(expected):
            raise NovaError("finding.evidence.testCount must equal the declared comparison family size.")
        if set(ids) != set(expected):
            raise NovaError("finding.evidence tests must cover exactly the declared comparison family.")
        correction = experiment["family"]["correction"]
        computed = _corrected_values(raw, correction)
        for index, (got, expected_q) in enumerate(zip(corrected, computed)):
            if not _same_float(got, expected_q):
                raise NovaError(
                    f"finding.evidence.tests[{index}].correctedPValue does not match the declared "
                    f"{correction} correction."
                )
    else:
        # Without the experiment the family correction cannot be checked; only the
        # structural requirement that every reported p-value carries a correction is checked.
        pass


def validate_finding(document: Any, experiment: dict | None = None) -> dict:
    """Validate ``nova.finding/0.1``; optionally bind it to a validated experiment."""
    if experiment is not None:
        validate_experiment(experiment)
    _keys(document, _FINDING_KEYS, "finding")
    if document["format"] != FINDING_FORMAT:
        raise NovaError(f"finding.format must be {FINDING_FORMAT!r}.")
    _text(document["experimentId"], "finding.experimentId")
    _hex_digest(document["experimentDigest"], "finding.experimentDigest")
    status = document["status"]
    if not isinstance(status, str) or status not in FINDING_STATUSES:
        raise NovaError("finding.status must be unreviewed, supported, refuted, or inconclusive.")
    if experiment is not None:
        if document["experimentId"] != experiment["experimentId"]:
            raise NovaError("finding.experimentId does not match the supplied experiment.")
        if document["experimentDigest"] != canonical_digest(experiment):
            raise NovaError("finding.experimentDigest does not match the supplied experiment.")
    evidence = document["evidence"]
    if evidence is None:
        if status != "unreviewed":
            raise NovaError("A finding with this status requires evidence; only unreviewed may have null evidence.")
    else:
        _validate_evidence(evidence, experiment)
    if experiment is not None:
        if status != "unreviewed":
            if evidence is None:
                raise NovaError("A reviewed finding requires evidence.")
            alpha = float(experiment["preregistration"]["alpha"])
            corrected = [float(t["correctedPValue"]) for t in evidence["tests"]]
            significant = any(q <= alpha for q in corrected)
            if status == "supported" and not significant:
                raise NovaError("A supported finding requires at least one corrected p-value at or below alpha.")
            if status == "refuted" and significant:
                raise NovaError("A refuted finding must not contain a corrected p-value at or below alpha.")
            if status == "inconclusive" and significant:
                raise NovaError("An inconclusive finding must not contain a corrected p-value at or below alpha.")
    elif status != "unreviewed":
        raise NovaError("A reviewed finding must be validated against its preregistered experiment.")
    return document


def derive_finding(experiment: dict, p_values: dict) -> dict:
    """Derive the canonical Finding for an experiment from per-comparison p-values."""
    validate_experiment(experiment)
    if not isinstance(p_values, dict):
        raise NovaError("p_values must be an object mapping comparison ids to p-values.")
    expected = [item["id"] for item in experiment["family"]["comparisons"]]
    if len(p_values) != len(expected) or set(p_values) != set(expected):
        raise NovaError("p_values must name every declared comparison exactly once.")
    raw: list[float] = []
    for ident in expected:
        value = p_values[ident]
        if type(value) not in (int, float):
            raise NovaError(f"p_values[{ident!r}] must be a finite number.")
        try:
            number = float(value)
        except OverflowError:
            raise NovaError(f"p_values[{ident!r}] must be a finite number.") from None
        if not math.isfinite(number) or not 0.0 <= number <= 1.0:
            raise NovaError(f"p_values[{ident!r}] must be between 0 and 1 inclusive.")
        raw.append(number)
    corrected = _corrected_values(raw, experiment["family"]["correction"])
    alpha = float(experiment["preregistration"]["alpha"])
    # No significant result is absence of evidence, not evidence against the hypothesis.
    status = "supported" if any(q <= alpha for q in corrected) else "inconclusive"
    finding = {
        "format": FINDING_FORMAT,
        "experimentId": experiment["experimentId"],
        "experimentDigest": canonical_digest(experiment),
        "status": status,
        "evidence": {
            "testCount": len(expected),
            "tests": [
                {"comparison": ident, "pValue": p, "correctedPValue": q}
                for ident, p, q in zip(expected, raw, corrected)
            ],
        },
    }
    validate_finding(finding, experiment)
    return finding


def read_experiment(data: bytes) -> dict:
    document = parse_json(data)
    return validate_experiment(document)


def read_finding(data: bytes, experiment: dict | None = None) -> dict:
    document = parse_json(data)
    return validate_finding(document, experiment)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nova-experiment",
        description="Validate a NOVA experiment or finding JSON document.",
    )
    parser.add_argument("document", help="experiment or finding JSON file")
    parser.add_argument("--experiment", help="validated experiment JSON file for a finding")
    args = parser.parse_args(argv)
    try:
        with open(args.document, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        document = parse_json(data)
        fmt = document.get("format") if isinstance(document, dict) else None
        if fmt == EXPERIMENT_FORMAT:
            validate_experiment(document)
            digest = canonical_digest(document)
            print(json.dumps({"valid": True, "format": fmt, "digest": digest}, sort_keys=True))
            return 0
        if fmt == FINDING_FORMAT:
            experiment = None
            if args.experiment:
                with open(args.experiment, "rb") as handle:
                    experiment = read_experiment(handle.read(MAX_BYTES + 1))
            validate_finding(document, experiment)
            print(json.dumps({"valid": True, "format": fmt}, sort_keys=True))
            return 0
        raise NovaError(f"Unsupported document format {fmt!r}.")
    except (OSError, NovaError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
