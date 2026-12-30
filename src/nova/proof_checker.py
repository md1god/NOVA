"""Small, independent proof-term checker for a bounded propositional fragment.

The kernel checks derivations in intuitionistic propositional logic relative to the
artifact's explicit assumptions. It does not interpret NOVA Core graphs, prove that
a subject implements the proposition, or establish the truth of external assumptions.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Mapping
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError
from .proof_artifact import validate_proof_artifact
from .json_limits import preflight_json_tokens

PROOF_TERM_FORMAT = "nova.proof-term"
PROOF_TERM_VERSION = "0.1"
CHECKER_ID = "nova.propositional-kernel"
CHECKER_VERSION = "0.1"
MAX_PAYLOAD_BYTES = 1_000_000
MAX_FORMULA_DEPTH = 64
MAX_FORMULA_NODES = 4_096
MAX_PROOF_DEPTH = 64
MAX_PROOF_NODES = 10_000
MAX_JSON_DEPTH = 256
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")


def _fail(where: str, message: str, *, unsupported: bool = False) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.UNSUPPORTED_OPERATION if unsupported else ErrorCode.INVALID_INPUT,
        category=ErrorCategory.UNSUPPORTED if unsupported else ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate object field {key!r}")
        result[key] = value
    return result


def _canonical_json(value: Any) -> bytes:
    try:
        return json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        _fail("proof term", "payload is not a bounded canonical JSON value.")


def _preflight_json_depth(source: str, where: str) -> None:
    """Reject excessive container nesting before json.loads constructs the object tree."""
    depth = 0
    in_string = False
    escaped = False
    for character in source:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                _fail(where, f"JSON nesting exceeds depth {MAX_JSON_DEPTH}.")
        elif character in "]}":
            depth -= 1


def _decode_payload_json(payload: dict[str, Any], where: str, *, kind: str) -> Any:
    if kind == "proof":
        if payload.get("format") != PROOF_TERM_FORMAT or payload.get("version") != PROOF_TERM_VERSION:
            _fail(where, "proof term format is not supported by this checker.", unsupported=True)
    else:
        if payload.get("language") != kind or payload.get("version") != "0.1":
            _fail(where, f"payload language must be {kind}/0.1.", unsupported=True)
    if payload.get("encoding") != "base64" or type(payload.get("data")) is not str:
        _fail(where, "payload must use base64 encoding.")
    encoded = payload["data"]
    max_encoded = 4 * ((MAX_PAYLOAD_BYTES + 2) // 3)
    if len(encoded) > max_encoded:
        _fail(where, f"payload exceeds the {MAX_PAYLOAD_BYTES}-byte checker limit.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        _fail(where, "payload is not valid base64.")
    if len(raw) > MAX_PAYLOAD_BYTES or base64.b64encode(raw).decode("ascii") != encoded:
        _fail(where, "payload is oversized or not canonical base64.")
    try:
        source = raw.decode("utf-8", errors="strict")
        _preflight_json_depth(source, where)
        preflight_json_tokens(source, where)
        value = json.loads(
            source,
            object_pairs_hook=_pairs,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError("non-finite JSON number")),
        )
    except (UnicodeDecodeError, ValueError, TypeError, RecursionError):
        _fail(where, "payload must be valid UTF-8 JSON without duplicate fields.")
    if _canonical_json(value) != raw:
        _fail(where, "payload JSON must use canonical UTF-8 encoding.")
    return value


def _formula(value: Any, state: dict[str, int], depth: int = 0) -> tuple:
    state["formula_nodes"] += 1
    if state["formula_nodes"] > MAX_FORMULA_NODES:
        _fail("proposition", f"formula exceeds {MAX_FORMULA_NODES} nodes.")
    if depth > MAX_FORMULA_DEPTH:
        _fail("proposition", f"formula exceeds depth {MAX_FORMULA_DEPTH}.")
    if type(value) is not dict or len(value) != 1:
        _fail("proposition", "each formula node must be a one-field object.")
    key, child = next(iter(value.items()))
    if key == "atom":
        if type(child) is not str or not _IDENTIFIER.fullmatch(child):
            _fail("proposition.atom", "must be an ASCII identifier of at most 64 characters.")
        return ("atom", child)
    if key == "false":
        if child is not True:
            _fail("proposition.false", "must be the boolean true.")
        return ("false",)
    if key not in {"and", "or", "implies"}:
        _fail("proposition", f"unknown connective {str(key)[:40]!r}.", unsupported=True)
    if type(child) is not list or len(child) != 2:
        _fail(f"proposition.{key}", "must contain exactly two formula operands.")
    return (key, _formula(child[0], state, depth + 1), _formula(child[1], state, depth + 1))


def _assumption_declaration(value: Any, state: dict[str, int], where: str) -> tuple[str, tuple]:
    if type(value) is not dict or set(value) != {"id", "proposition"}:
        _fail(where, "must contain exactly id and proposition.")
    name = value["id"]
    if type(name) is not str or not _IDENTIFIER.fullmatch(name):
        _fail(f"{where}.id", "must be an ASCII identifier of at most 64 characters.")
    return name, _formula(value["proposition"], state)


def _check_term(
    term: Any,
    environment: Mapping[str, tuple],
    state: dict[str, int],
    depth: int = 0,
) -> tuple:
    state["proof_nodes"] += 1
    if state["proof_nodes"] > MAX_PROOF_NODES:
        _fail("proof term", f"proof exceeds {MAX_PROOF_NODES} nodes.")
    if depth > MAX_PROOF_DEPTH:
        _fail("proof term", f"proof exceeds depth {MAX_PROOF_DEPTH}.")
    if type(term) is not dict or type(term.get("rule")) is not str:
        _fail("proof term", "each term must be an object with a rule.")
    rule = term["rule"]

    if rule == "assumption":
        if set(term) != {"rule", "id"}:
            _fail("proof term.assumption", "must contain exactly rule and id.")
        name = term["id"]
        if type(name) is not str or name not in environment:
            _fail("proof term.assumption", "refers to an assumption not in scope.")
        return environment[name]

    if rule == "imp_intro":
        if set(term) != {"rule", "assumption", "body"}:
            _fail("proof term.imp_intro", "must contain exactly rule, assumption and body.")
        name, premise = _assumption_declaration(term["assumption"], state, "proof term.imp_intro.assumption")
        if name in environment:
            _fail("proof term.imp_intro", "assumption identifiers may not shadow an existing assumption.")
        inner = dict(environment)
        inner[name] = premise
        result = _check_term(term["body"], inner, state, depth + 1)
        return ("implies", premise, result)

    if rule == "imp_elim":
        if set(term) != {"rule", "function", "argument"}:
            _fail("proof term.imp_elim", "must contain exactly rule, function and argument.")
        function = _check_term(term["function"], environment, state, depth + 1)
        argument = _check_term(term["argument"], environment, state, depth + 1)
        if len(function) != 3 or function[0] != "implies" or function[1] != argument:
            _fail("proof term.imp_elim", "function and argument propositions do not match.")
        return function[2]

    if rule == "and_intro":
        if set(term) != {"rule", "left", "right"}:
            _fail("proof term.and_intro", "must contain exactly rule, left and right.")
        return (
            "and",
            _check_term(term["left"], environment, state, depth + 1),
            _check_term(term["right"], environment, state, depth + 1),
        )

    if rule in {"and_elim_left", "and_elim_right"}:
        if set(term) != {"rule", "pair"}:
            _fail(f"proof term.{rule}", "must contain exactly rule and pair.")
        pair = _check_term(term["pair"], environment, state, depth + 1)
        if len(pair) != 3 or pair[0] != "and":
            _fail(f"proof term.{rule}", "pair term does not prove a conjunction.")
        return pair[1] if rule == "and_elim_left" else pair[2]

    if rule in {"or_intro_left", "or_intro_right"}:
        required = {"rule", "proof", "right"} if rule == "or_intro_left" else {"rule", "left", "proof"}
        if set(term) != required:
            _fail(f"proof term.{rule}", "has missing or unknown fields.")
        proof = _check_term(term["proof"], environment, state, depth + 1)
        other_key = "right" if rule == "or_intro_left" else "left"
        other = _formula(term[other_key], state)
        return ("or", proof, other) if rule == "or_intro_left" else ("or", other, proof)

    if rule == "or_elim":
        required = {"rule", "proof", "left_case", "right_case"}
        if set(term) != required:
            _fail("proof term.or_elim", "has missing or unknown fields.")
        disjunction = _check_term(term["proof"], environment, state, depth + 1)
        if len(disjunction) != 3 or disjunction[0] != "or":
            _fail("proof term.or_elim", "scrutinee does not prove a disjunction.")
        results = []
        for key, expected in (("left_case", disjunction[1]), ("right_case", disjunction[2])):
            case = term[key]
            if type(case) is not dict or set(case) != {"assumption", "body"}:
                _fail(f"proof term.or_elim.{key}", "must contain exactly assumption and body.")
            name, premise = _assumption_declaration(
                case["assumption"], state, f"proof term.or_elim.{key}.assumption"
            )
            if premise != expected or name in environment:
                _fail(f"proof term.or_elim.{key}", "branch assumption does not match or shadows the disjunct.")
            inner = dict(environment)
            inner[name] = premise
            results.append(_check_term(case["body"], inner, state, depth + 1))
        if results[0] != results[1]:
            _fail("proof term.or_elim", "both branches must prove the same conclusion.")
        return results[0]

    if rule == "false_elim":
        if set(term) != {"rule", "proof", "target"}:
            _fail("proof term.false_elim", "must contain exactly rule, proof and target.")
        premise = _check_term(term["proof"], environment, state, depth + 1)
        if premise != ("false",):
            _fail("proof term.false_elim", "premise does not prove false.")
        return _formula(term["target"], state)

    _fail("proof term.rule", f"unsupported proof rule {rule[:64]!r}.", unsupported=True)


def check_proof(
    proposition: Any,
    assumptions: Mapping[str, Any],
    proof: Any,
) -> dict[str, Any]:
    """Check a proof tree against a formula and an explicit, scoped assumption map."""
    if type(assumptions) is not dict or len(assumptions) > 1024:
        _fail("proof assumptions", "must be a mapping of at most 1024 identifiers.")
    state = {"formula_nodes": 0, "proof_nodes": 0}
    target = _formula(proposition, state)
    environment: dict[str, tuple] = {}
    for name, formula in assumptions.items():
        if type(name) is not str or not _IDENTIFIER.fullmatch(name):
            _fail("proof assumptions", "assumption ids must be ASCII identifiers.")
        if name in environment:
            _fail("proof assumptions", "assumption ids must be unique.")
        environment[name] = _formula(formula, state)
    conclusion = _check_term(proof, environment, state)
    if conclusion != target:
        _fail("proof conclusion", "proof term does not establish the artifact proposition.")
    return {
        "status": "checked",
        "checker": {"id": CHECKER_ID, "version": CHECKER_VERSION},
        "assumption_count": len(environment),
        "proof_nodes": state["proof_nodes"],
        "formula_nodes": state["formula_nodes"],
    }


def check_proof_artifact(value: Any) -> dict[str, Any]:
    """Check a proof-artifact envelope's propositional derivation, relative to its assumptions."""
    artifact = validate_proof_artifact(value)
    proposition = _decode_payload_json(artifact["proposition"], "proof artifact.proposition",
                                       kind="nova.proposition")
    if type(artifact["assumptions"]) is not list:
        _fail("proof artifact.assumptions", "must be an array.")
    assumptions: dict[str, Any] = {}
    for index, item in enumerate(artifact["assumptions"]):
        language = item["statement"].get("language")
        if language not in {"nova.assumption", "nova.proposition"}:
            _fail(f"proof artifact.assumptions[{index}]", "assumption language is not supported.", unsupported=True)
        statement = _decode_payload_json(
            item["statement"], f"proof artifact.assumptions[{index}].statement", kind=language
        )
        assumptions[item["id"]] = statement
    proof = _decode_payload_json(artifact["proof"], "proof artifact.proof", kind="proof")
    return check_proof(proposition, assumptions, proof)
