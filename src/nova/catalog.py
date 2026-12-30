"""Machine-readable catalog of NOVA operations and experiment-validation workflow.

The catalog is generated from source-of-truth registries. No model is called.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import bytes as bytes_mod, int64, numeric, text as text_mod, uint64
from .core import DEFAULT_LIMITS, OPS
from .errors import NovaError
from .experiment import (
    CORRECTIONS,
    EXPERIMENT_FORMAT,
    FINDING_FORMAT,
    MAX_COMPARISONS,
    MAX_DATA_REFERENCES,
    MAX_PERMUTATIONS,
    canonical_digest,
    derive_finding,
    parse_json as parse_experiment_json,
    validate_experiment,
    validate_finding,
)

CATALOG_FORMAT = "nova.operation-catalog/0.1"

_DOMAIN_BY_PREFIX = (
    ("core.stats.", "stats"),
    ("core.f64m.", "matrix"),
    ("core.f64.", "f64"),
    ("core.f64a.", "array"),
    ("core.i64.", "i64"),
    ("core.u64.", "u64"),
    ("core.bytes.", "bytes"),
    ("core.str.", "text"),
    ("core.text.", "text"),
    ("core.i32.", "i32"),
    ("core.bool.", "bool"),
    ("core.region.", "control"),
    ("core.loop.", "control"),
    ("core.", "core"),
)

# Stats ops that produce or consume experiment evidence. This is explicit so a
# proposed experiment can be checked against the actual implementation surface.
EXPERIMENT_OP_KINDS = {
    "core.stats.permutation_test.corr": "permutation_test",
    "core.stats.permutation_test.mean_diff": "permutation_test",
    "core.stats.permutation_test.spearman": "permutation_test",
    "core.stats.scan.corr.p": "family_scan",
    "core.stats.scan.corr.r": "family_scan",
    "core.stats.scan.spearman.p": "family_scan",
    "core.stats.scan.spearman.r": "family_scan",
    "core.stats.fisher_exact": "contingency_test",
    "core.stats.chi_square": "contingency_test",
    "core.stats.cohens_d": "effect_size",
    "core.stats.bootstrap_ci.mean": "bootstrap_ci",
    "core.stats.bootstrap_ci.corr": "bootstrap_ci",
    "core.stats.bootstrap_ci.mean_diff": "bootstrap_ci",
    "core.stats.bootstrap_ci.median": "bootstrap_ci",
    "core.stats.p_adjust.bonferroni": "p_adjustment",
    "core.stats.p_adjust.bh": "p_adjustment",
    "core.stats.confirm.bh": "confirmation",
    "core.stats.power.two_proportion": "power",
    "core.stats.mde.two_proportion": "mde",
    "core.stats.split.discovery": "split",
    "core.stats.split.holdout": "split",
}

# Only real hypothesis-test operations may be declared as preregistration.test.
# Adjustments, confirmations, splits, power/MDE, scans, effect sizes and CIs do
# not by themselves produce the per-comparison hypothesis-test p-values that a
# preregistered experiment declaration names.
HYPOTHESIS_TEST_OPS = {
    name for name, kind in EXPERIMENT_OP_KINDS.items()
    if kind in {"permutation_test", "contingency_test"}
}


def _domain(name: str) -> str:
    for prefix, domain in _DOMAIN_BY_PREFIX:
        if name.startswith(prefix):
            return domain
    return "other"


def _op_entry(name: str, spec: tuple[tuple[str, ...], tuple[str, ...], str]) -> dict[str, Any]:
    inputs, input_types, output = spec
    entry: dict[str, Any] = {
        "name": name,
        "domain": _domain(name),
        "inputs": list(inputs),
        "input_types": list(input_types),
        "output": output,
        "deterministic": True,
    }
    kind = EXPERIMENT_OP_KINDS.get(name)
    if kind is not None:
        entry["experiment_kind"] = kind
    return entry


def build_catalog() -> dict[str, Any]:
    """Return the deterministic machine-readable operation catalog."""
    operations = [_op_entry(name, OPS[name]) for name in sorted(OPS)]
    experiment_ops = [op["name"] for op in operations if "experiment_kind" in op]
    return {
        "format": CATALOG_FORMAT,
        "source": {
            "core_ops": len(OPS),
            "numeric_ops": len(numeric.NUM_OPS),
            "i64_ops": len(int64.I64_OPS),
            "u64_ops": len(uint64.U64_OPS),
            "bytes_ops": len(bytes_mod.BYTES_OPS),
            "text_ops": len([name for name in OPS if name.startswith(("core.str.", "core.text."))]),
        },
        "experiment": {
            "experiment_format": EXPERIMENT_FORMAT,
            "finding_format": FINDING_FORMAT,
            "corrections": sorted(CORRECTIONS),
            "max_data_references": MAX_DATA_REFERENCES,
            "max_comparisons": MAX_COMPARISONS,
            "max_permutations": MAX_PERMUTATIONS,
            "operations": experiment_ops,
        },
        "operations": operations,
    }


def _load_json_object(data: bytes, where: str) -> dict[str, Any]:
    # Reuse experiment.parse_json so duplicate keys / invalid JSON are rejected the
    # same way as other NOVA experiment documents (fail closed, no last-wins).
    value = parse_experiment_json(data)
    if not isinstance(value, dict):
        raise NovaError(f"{where} must be a JSON object.")
    return value


def _comparison_ids(experiment: dict[str, Any]) -> list[str]:
    return [item["id"] for item in experiment["family"]["comparisons"]]


def _validate_p_values_map(p_values: Any, experiment: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(p_values, dict):
        raise NovaError("proposal.p_values must be an object keyed by comparison id.")
    expected = _comparison_ids(experiment)
    if len(p_values) != len(expected) or set(p_values) != set(expected):
        raise NovaError("proposal.p_values must name every declared comparison exactly once.")
    return {ident: p_values[ident] for ident in expected}


def _validate_observations(observations: Any, experiment: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if not isinstance(observations, dict):
        raise NovaError("proposal.observations must be an object keyed by comparison id.")
    expected = _comparison_ids(experiment)
    if len(observations) != len(expected) or set(observations) != set(expected):
        raise NovaError("proposal.observations must name every declared comparison exactly once.")
    out: dict[str, dict[str, Any]] = {}
    for ident in expected:
        item = observations[ident]
        if not isinstance(item, dict):
            raise NovaError(f"proposal.observations[{ident!r}] must be an object.")
        out[ident] = item
    return out


def _recompute_p_values(experiment: dict[str, Any], observations: dict[str, dict[str, Any]]) -> dict[str, float]:
    """Recompute p-values from supplied raw observations using the declared test.

    This executes the declared hypothesis-test operation deterministically. It
    does not prove hypothesis truth, authorship, pre-registration time, or that
    the supplied observations correspond to any external dataset.
    """
    test = experiment["preregistration"]["test"]
    prereg = experiment["preregistration"]
    spec = OPS.get(test)
    if spec is None:
        raise NovaError(f"experiment.preregistration.test is not a cataloged operation: {test!r}")
    input_names, _, output_type = spec
    if output_type != "f64":
        raise NovaError(f"experiment.preregistration.test must produce an f64 p-value: {test!r}")
    kind = EXPERIMENT_OP_KINDS.get(test)
    if kind not in {"permutation_test", "contingency_test"}:
        raise NovaError(f"experiment.preregistration.test is not a hypothesis-test operation: {test!r}")

    result: dict[str, float] = {}
    for ident, obs in observations.items():
        where = f"proposal.observations[{ident!r}]"
        if kind == "permutation_test":
            # Permutation tests take (x, y, permutations, seed). Use the
            # preregistered permutations/seed so replay is bound to the declared
            # experiment parameters.
            expected_keys = {"x", "y"}
            extra = set(obs) - expected_keys
            missing = expected_keys - set(obs)
            if missing or extra:
                raise NovaError(f"{where}: missing fields {sorted(missing)}, unknown fields {sorted(extra)}.")
            args = [obs["x"], obs["y"], prereg["permutations"], prereg["seed"]]
        else:
            # Contingency tests (fisher_exact/chi_square) take (a,b,c,d).
            expected_keys = set(input_names)
            extra = set(obs) - expected_keys
            missing = expected_keys - set(obs)
            if missing or extra:
                raise NovaError(f"{where}: missing fields {sorted(missing)}, unknown fields {sorted(extra)}.")
            args = [obs[name] for name in input_names]

        # Validate/coerce argument shapes through the same numeric normalizer used
        # by the runtime, then execute the real operation implementation.
        normalized_args: list[Any] = []
        for name, arg in zip(input_names, args):
            arg_type = spec[1][list(input_names).index(name)]
            normalized_args.append(
                numeric.normalize(arg, arg_type, f"{where}.{name}", DEFAULT_LIMITS.max_array_length)
            )
        value = numeric.evaluate(test, normalized_args, where, DEFAULT_LIMITS)
        try:
            p_value = float(value)
        except (TypeError, ValueError, OverflowError):
            raise NovaError(f"{where}: test did not return a finite p-value.") from None
        if not (p_value == p_value and abs(p_value) != float("inf")) or not 0.0 <= p_value <= 1.0:
            raise NovaError(f"{where}: test returned a non-probability p-value.")
        result[ident] = p_value
    return result


def validate_experiment_proposal(proposal: Any) -> dict[str, Any]:
    """Validate a proposed experiment and replay its deterministic decision.

    Accepted proposal shapes:
      {"experiment": <nova.experiment/0.1>, "p_values": {"comparison_id": p, ...}}
      {"experiment": <nova.experiment/0.1>, "finding": <nova.finding/0.1>}
      {"experiment": <nova.experiment/0.1>, "p_values": {...}, "finding": <...>}
      {"experiment": <nova.experiment/0.1>, "observations": {"comparison_id": {...}, ...}}
      {"experiment": <nova.experiment/0.1>, "observations": {...}, "p_values": {...}, "finding": <...>}

    The proposal is accepted only when validation passes and the derived finding is
    identical to the supplied finding (when present). When observations are
    supplied, p-values are recomputed from the raw observation inputs using the
    declared hypothesis-test operation and preregistered parameters. No model is
    called.
    """
    if not isinstance(proposal, dict):
        raise NovaError("proposal must be an object.")
    allowed = {"experiment", "p_values", "finding", "observations"}
    extra = set(proposal) - allowed
    if "experiment" not in proposal or extra:
        raise NovaError(f"proposal must contain experiment and optional p_values/finding/observations; unknown: {sorted(extra)}")
    if "p_values" not in proposal and "finding" not in proposal and "observations" not in proposal:
        raise NovaError("proposal must contain p_values, finding, or observations.")

    experiment = validate_experiment(proposal["experiment"])
    catalog = build_catalog()
    known = set(catalog["experiment"]["operations"])
    declared_test = experiment["preregistration"]["test"]
    if declared_test not in known:
        raise NovaError(f"experiment.preregistration.test is not a cataloged operation: {declared_test!r}")
    if declared_test not in HYPOTHESIS_TEST_OPS:
        raise NovaError(
            "experiment.preregistration.test must name a real hypothesis-test operation "
            f"(permutation/contingency test), not {declared_test!r}."
        )

    result: dict[str, Any] = {
        "accepted": True,
        "experimentDigest": canonical_digest(experiment),
        "declaredTest": declared_test,
    }

    # Recompute p-values from supplied raw observations when present. This is a
    # deterministic execution of the declared test operation; it does not prove
    # hypothesis truth, authorship, pre-registration time, or external data identity.
    derived = None
    p_values_source = None
    recomputed_p_values = None
    if "observations" in proposal:
        observations = _validate_observations(proposal["observations"], experiment)
        recomputed_p_values = _recompute_p_values(experiment, observations)
        derived = derive_finding(experiment, recomputed_p_values)
        result["derivedFinding"] = derived
        result["recomputedPValues"] = dict(recomputed_p_values)
        p_values_source = "observations"

    if "p_values" in proposal:
        p_values = _validate_p_values_map(proposal["p_values"], experiment)
        if recomputed_p_values is not None:
            for ident in _comparison_ids(experiment):
                if float(p_values[ident]) != recomputed_p_values[ident]:
                    raise NovaError(
                        f"proposal.p_values[{ident!r}] does not match p-value recomputed from observations."
                    )
        else:
            derived = derive_finding(experiment, p_values)
            result["derivedFinding"] = derived
            p_values_source = "proposal"

    if "finding" in proposal:
        finding = validate_finding(proposal["finding"], experiment)
        result["findingDigest"] = canonical_digest(finding)
        if derived is None:
            # Replay the deterministic decision from the finding's own p-values.
            p_values = {item["comparison"]: item["pValue"] for item in finding["evidence"]["tests"]}
            derived = derive_finding(experiment, p_values)
            result["derivedFinding"] = derived
            p_values_source = "finding"
        if finding != derived:
            raise NovaError("proposal finding does not match the replayed finding derived from the experiment.")
        result["finding"] = finding
    else:
        result["finding"] = derived

    result["derived"] = True
    result["p_values_recomputed"] = recomputed_p_values is not None
    result["p_values_source"] = p_values_source
    result["status"] = derived["status"] if derived is not None else "validated"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nova-op-catalog")
    parser.add_argument("--validate-proposal", metavar="FILE",
                        help="Validate and replay a proposal JSON file; prints result JSON.")
    parser.add_argument("--pretty", action="store_true", help="Indent JSON output.")
    args = parser.parse_args(argv)
    indent = 2 if args.pretty else None
    try:
        if args.validate_proposal:
            try:
                with open(args.validate_proposal, "rb") as handle:
                    proposal = _load_json_object(handle.read(), "proposal")
            except OSError as exc:
                raise NovaError(f"cannot read proposal {args.validate_proposal!r}: {exc.strerror or exc.__class__.__name__}") from None
            payload = validate_experiment_proposal(proposal)
        else:
            payload = build_catalog()
    except NovaError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(payload, ensure_ascii=False, indent=indent, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
