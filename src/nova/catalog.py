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



# ---------------------------------------------------------------------------
# Feature/status manifest generation (U0-5)
# ---------------------------------------------------------------------------

FEATURE_STATUS_FORMAT = "nova-feature-status/1"
FEATURE_STATUS_AS_OF = "2026-12-31"

FEATURE_SPECS = [{'id': 'core.graph.dag',
  'status': 'implemented',
  'scope': 'Versioned JSON graph with nodes, typed values, dependencies, cycle rejection, and '
           'graph outputs.',
  'executors': ['validator', 'reference-interpreter', 'python-backend'],
  'limits': ['Straight-line acyclic dataflow is the base model; a partial bounded scalar loop-fold '
             'extension exists, but general runtime branches are not implemented.']},
 {'id': 'frontend.nova-text',
  'status': 'partial',
  'scope': 'Small line-oriented authoring syntax lowering to Core Graph JSON.',
  'executors': ['nova-text-parser'],
  'limits': ['Not a general-purpose language; parser subset only.']},
 {'id': 'types.i32-bool',
  'status': 'implemented',
  'scope': 'i32 and bool inputs, constants, operations, and outputs.',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier']},
 {'id': 'types.f64-f64-array',
  'status': 'partial',
  'scope': 'Finite f64 scalar values and immutable one-dimensional f64 arrays for the scientific '
           'extension.',
  'executors': ['validator',
                'reference-interpreter',
                'python-backend',
                'browser-verifier',
                'wasm-backend'],
  'limits': ['Browser verifier supports f64[] len, get, dot, sum, mean, min and max (maximum '
             '1,000,000 elements); remaining array operations and array-based statistical '
             'extensions are unsupported. Integers exactly at ±2^53 are accepted in f64/f64[] '
             'positions; integers outside that range are unsupported rather than rounded or '
             'misclassified as invalid.',
             'WASM supports only one bounded row-major core.f64m.transpose path: one f64[] input, '
             'one f64[] output, host-planned wasm32 memory, finite little-endian binary64, '
             'positive dimensions, exact shape, max_array_length, max_matrix_work, and a 64-MiB '
             'aggregate batch linear-memory cap. Matrix multiplication and other array operations '
             'remain unsupported.']},
 {'id': 'types.i64',
  'status': 'partial',
  'scope': 'Checked add/sub/mul/div/rem, comparisons, inputs, constants and explicit casts '
           '(core.i32.to_i64, core.i64.to_i32.checked).',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier'],
  'limits': ['Both Python executors share src/nova/int64.py, so i64 is not independently '
             'implemented there.',
             'The browser verifier uses a separate BigInt implementation; differential tests cover '
             'arithmetic/overflow, all six comparisons, and both explicit casts.']},
 {'id': 'types.u64',
  'status': 'partial',
  'scope': 'u64 inputs, constants, checked add/sub/mul/div/rem arithmetic, comparisons, and '
           'explicit checked casts (core.i64.to_u64.checked, core.u64.to_i64.checked).',
  'executors': ['validator',
                'reference-interpreter',
                'python-backend',
                'browser-verifier',
                'wasm-backend'],
  'limits': ['WASM supports scalar u64 operations using unsigned i64 opcodes; u64 is not a '
             'supported loop/conditional-region state type, and u64 arrays are unsupported.',
             'Browser verifier uses a separate JS/BigInt implementation; differential tests cover '
             'arithmetic/overflow, comparisons, and both explicit casts.',
             'Python executors share the same implementation path; browser is an independent '
             'implementation.']},
 {'id': 'types.str-and-normalize-arabic',
  'status': 'partial',
  'scope': 'str inputs/constants and core.str.normalize_arabic.arabic_1 (versioned deterministic '
           "Arabic normalization form 'arabic_1').",
  'executors': ['validator', 'reference-interpreter', 'python-backend'],
  'limits': ["Only the versioned 'arabic_1' normalization form is implemented; no general string "
             'library.',
             'Browser verifier and WASM backend do not support str / normalize_arabic and must '
             'report unsupported/fail closed.',
             'Normalization is deterministic/pure but not a claim of linguistic completeness.']},
 {'id': 'ops.text-frequency',
  'status': 'partial',
  'scope': 'Bounded token and ordered n-gram frequency Core operations over str inputs, with '
           'explicit versioned tokenization/normalization and canonical JSON-string results.',
  'executors': ['validator', 'reference-interpreter', 'python-backend'],
  'limits': ['Only core.text.token.frequency and core.text.ngram.frequency are implemented; '
             'tokenizer whitespace_1 uses a pinned whitespace table (Unicode White_Space plus '
             'U+001C–U+001F ASCII separators) and preserves punctuation.',
             'Normalization is explicit: none or the existing arabic_1 form; there is no implicit '
             'case folding or normalization.',
             'Inputs and normalized text are capped at 16 MiB UTF-8; tokens at 1,000,000; '
             'serialized results at 64 MiB; n-gram work at 20,000,000 window-token visits.',
             'Browser verifier, WASM and Native C11 reject/report these text operations as '
             'unsupported.',
             'This does not implement typed map/list results, FFT/IFFT, filters, spectra, audio '
             'decoding, or audio frequency statistics; S3-1 remains partial.']},
 {'id': 'control.loop-fold',
  'status': 'partial',
  'scope': 'core.loop.fold: bounded data-dependent loop over a body graph (state variables, '
           'continue flag, max_iters; hitting the limit is an error).',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier'],
  'limits': ['Loop body nodes may produce only scalar bool/i32/i64/f64 values; arrays and '
             'variable-cost statistical operations are rejected.',
             'No nesting; body graphs cannot declare capabilities or contracts.',
             'Browser verifier replays up to 5,000,000 body-node evaluations; longer loops report '
             'unsupported.',
             'Not yet frozen in the formal specification; the draft documents the experimental '
             'boundary.',
             'Each loop body iteration is limited by the remaining max_cells budget (body budget = '
             'max_cells - cells so far); body results do not accumulate across iterations.']},
 {'id': 'control.conditional-regions',
  'status': 'partial',
  'scope': 'Experimental core.region.if: statically validated pure scalar then/else graph regions '
           'with identical explicit inputs and one same-typed scalar result; executes only the '
           'selected region; pure conditional nesting is bounded to 16 levels.',
  'executors': ['validator',
                'reference-interpreter',
                'python-backend',
                'browser-verifier',
                'wasm-backend'],
  'limits': ['Both regions are validated before execution; only the selected region is evaluated.',
             'Recursive conditional-region graph references are rejected before execution or '
             'compilation.',
             'Regions cannot use implicit captures, arrays, capabilities, contracts, effects, or '
             'nested loops; pure nested conditionals are allowed up to 16 levels.',
             'Reference interpreter accounts selected-region node visits in its optional Budget; '
             'Python backend and WASM backend do not enforce that Budget.',
             'Browser verifier caps cumulative selected-region replay at 5,000,000 region-node '
             'evaluations and reports larger replays as unsupported.',
             'WASM lazily lowers only pure bool/i32/i64 branches, including branches inside '
             'bounded loop bodies; other branch types remain unsupported. This is not the general '
             'Core v1 control-flow model.']},
 {'id': 'types.u32-u64-f32',
  'status': 'partial',
  'scope': 'Constant-only u32/f32 type paths remain limited. (u64 is a separate general typed '
           'feature; see types.u64.)',
  'executors': ['validator', 'reference-interpreter'],
  'limits': ['Not general input or operation types for u32/f32; f32 constant handling does not '
             'establish IEEE-754 binary32 rounding semantics.',
             'u64 was promoted to a general typed value (see types.u64); this entry no longer '
             'describes u64 as constant-only.']},
 {'id': 'types.bytes-tensor-tuple',
  'status': 'proposed',
  'scope': 'Future structural, byte-sequence, and tensor types.'},
 {'id': 'ops.i32-bool',
  'status': 'implemented',
  'scope': 'Checked and wrapping i32 arithmetic, comparisons, boolean operations, and selection.',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier']},
 {'id': 'ops.f64-scalar',
  'status': 'implemented',
  'scope': 'Finite scalar f64 arithmetic, comparison, negation, absolute value, square root, and '
           'i32-to-f64 conversion.',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier'],
  'limits': ['The browser verifier implements the scalar f64 operation subset, including sqrt. '
             'Finite shared differential vectors cover scalar arithmetic and comparisons; focused '
             'regression tests cover this scalar subset. Browser f64[] support is tracked under '
             'types.f64-f64-array; deterministic rank/Spearman/scan-r, categorical, p-adjust, '
             'confirmation, and split statistics plus bounded seeded two-proportion power/MDE are '
             'replayed, while other PRNG-dependent statistical operations remain unsupported. '
             'These are finite checks, not an exhaustive proof for every binary64 input.']},
 {'id': 'ops.scientific-statistics',
  'status': 'partial',
  'scope': 'Array statistics, Pearson correlation, seeded permutation tests, bootstrap, effect '
           'size, p-value adjustment, two-proportion power/MDE, and assertion operations. Includes '
           '`core.stats.fisher_exact(a,b,c,d:i32)->f64`, '
           '`core.stats.chi_square(a,b,c,d:i32)->f64`, '
           '`core.stats.bootstrap_ci.median(x:f64[],resamples:i32,seed:i32,alpha:f64)->f64[]` '
           '(merged PR #167), and '
           '`core.stats.power.two_proportion`/`core.stats.mde.two_proportion` (partial '
           'cross-backend runtime).',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier'],
  'limits': ['Browser verifier replays deterministic f64a.rank, f64a.corr.pearson/corr.spearman, '
             'f64a.var.sample/std.sample/append, stats.cohens_d, scan.corr.r, scan.spearman.r, '
             'fisher_exact, chi_square, p_adjust.bonferroni, p_adjust.bh, confirm.bh, '
             'split.discovery and split.holdout, plus bounded seeded power.two_proportion and '
             'mde.two_proportion (same default input/work limits; work above the 5,000,000-unit '
             'browser replay budget is unsupported); other PRNG-dependent statistical operations '
             '(bootstrap/permutation/scan) and the remaining f64[] operations are unsupported; '
             'len, get, sum, mean, min and max are supported for f64[] arrays.',
             'Fisher exact, chi_square, power.two_proportion, and mde.two_proportion are replayed '
             'by the reference interpreter, Python backend, and browser verifier; '
             'bootstrap_ci.median is supported by the reference interpreter and Python backend '
             'only; WASM rejects these statistical operations as unsupported.',
             'Fisher exact uses exact two-sided probability<=observed arithmetic and fails closed '
             'if a positive exact p-value underflows to binary64 zero. Chi-square is Pearson 2x2, '
             'df=1, no continuity correction, using portable fixed-precision Decimal Q(1/2,x) with '
             'no libm transcendental calls; it fails closed on binary64 underflow. Median '
             'bootstrap uses deterministic SplitMix64 and an overflow-safe midpoint. '
             'Two-proportion power/MDE use deterministic SplitMix64, exact rational Fisher '
             'decisions compared against exact binary64 alpha, and 24-step common-random-numbers '
             'MDE bisection; browser replay is capped at 5,000,000 work units.']},
 {'id': 'contracts.requires-ensures',
  'status': 'implemented',
  'scope': 'Runtime precondition and postcondition checks over bool nodes; these are checks, not '
           'formal proofs.',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier']},
 {'id': 'contracts.static-restricted-proof',
  'status': 'partial',
  'scope': 'Contract report plus sound, incomplete abstract interpretation of pure bool/i32 '
           'contracts: direct input-vs-constant preconditions (with and/or/not), interval '
           'arithmetic without overflow uncertainty, comparisons, and boolean select; statuses '
           'proven, disproven, unproved, and vacuous.',
  'executors': ['nova.contracts'],
  'limits': ['Not a general theorem prover, SMT solver, or proof checker; overflow uncertainty, '
             'arrays, f64, i64, loops, regions, effects, and non-constant relational preconditions '
             'are reported unproved.',
             'Run-time require/ensure checks remain authoritative; a static proof covers only the '
             'restricted fragment.']},
 {'id': 'experiments.schema-validation',
  'status': 'implemented',
  'scope': 'Standalone strict JSON validators for preregistered nova.experiment/0.1 documents and '
           'nova.finding/0.1 findings: hypothesis/null model, preregistration, hashed data '
           'references, comparison family, canonical digest binding, correction recomputation, and '
           'fail-closed finding status rules.',
  'executors': ['experiment-validator'],
  'limits': ['Schema and consistency validation only; it does not execute experiments, replay '
             'archives, or prove scientific claims.',
             'The validator enforces fail-closed JSON shape and correction/status consistency, but '
             'it cannot judge whether a hypothesis is scientifically falsifiable or whether a data '
             'hash corresponds to authentic data.']},
 {'id': 'effects.capabilities',
  'status': 'partial',
  'scope': 'Initial trace effect with declared capability and fail-closed runtime grant checks; '
           'v0.3 receipts record trusted-base identities and per-step effect assumptions.',
  'executors': ['validator', 'reference-interpreter', 'python-backend', 'browser-verifier'],
  'limits': ['Browser verifier supports only declared Trace.Write capabilities with core.i32.trace '
             'in v0.3 receipts, replayed as identity under the checked trusted assumption; the '
             'effect itself is not performed and other authorities/effects are unsupported.',
             'Effect assumptions record explicit trust, not proof of host honesty or effect '
             'correctness; no complete capability lifecycle, delegation, or production sandbox.']},
 {'id': 'runtime.execution-budgets',
  'status': 'partial',
  'scope': 'max_steps, estimated max_work, and result cells (max_cells) in the reference '
           'interpreter.',
  'executors': ['reference-interpreter'],
  'limits': ['Not enforced by Python backend or browser verifier; not wall-clock, CPU, memory, or '
             'OS isolation.',
             'Loop body iterations are limited by the remaining cells; body results do not '
             'accumulate across iterations.']},
 {'id': 'runtime.memory-model',
  'status': 'proposed',
  'scope': 'Ownership, aliasing, lifetimes, allocation, and resource cleanup.'},
 {'id': 'runtime.control-flow',
  'status': 'proposed',
  'scope': 'General control flow, function calls, and region semantics beyond the narrow '
           'experimental pure-scalar core.region.if and bounded scalar core.loop.fold subsets.'},
 {'id': 'compiler.native-backends',
  'status': 'proposed',
  'scope': 'Native CPU, GPU, WASI, and other target lowering (the small WebAssembly subset in Node '
           'is tracked under compiler.wasm-backend).'},
 {'id': 'compiler.wasm-backend',
  'status': 'partial',
  'scope': 'src/nova/wasm.py lowers validated bool/i32/i64/u64 scalar graphs (checked and wrapping '
           'i32, checked i64, checked unsigned u64 arithmetic/comparisons/casts, boolean '
           'operations and select, constants, inputs, outputs, requires/ensures, core.loop.fold '
           'for its validated state types, and lazy pure core.region.if branches for bool/i32/i64) '
           'to a .wasm binary and runs it in Node. It additionally supports a narrow, bounded '
           'row-major f64[] ABI with one input, one core.f64m.transpose node, and one output; '
           'conformance run 52074040806 reported 97/140 supported cases, 43 skipped as unsupported '
           'and 0 failures.',
  'executors': ['wasm-backend'],
  'limits': ['Subset only: scalar f64, matrix multiplication, general f64[] operations, '
             "statistics, capabilities, effects and trace raise 'unsupported by the wasm backend' "
             'at compile time. The one supported f64[] transpose path uses host-planned wasm32 '
             'memory, finite little-endian binary64, positive dimensions, exact shape, '
             'max_array_length/max_matrix_work, and a 64-MiB aggregate batch-memory cap. u64 '
             'remains supported for scalar operations but is excluded from loop/conditional-region '
             'state by the shared validators. Unsupported conformance cases are reported as '
             'skipped, never as passes.',
             'The hand-written binary encoder and the lowering are one maintainer-written '
             'component and part of the trusted base; correctness evidence is differential testing '
             '(conformance fixtures, seeded random i32/i64 runs, dedicated u64 arithmetic/cast '
             'boundary tests, and loop examples) against the reference interpreter, not a proof.',
             'No sandbox claim: execution happens in Node with no isolation added by NOVA, and '
             'execution budgets are not enforced.',
             'No performance claim beyond one indicative run recorded in benchmarks/RESULTS.md.']},
 {'id': 'tooling.package-manager-ide',
  'status': 'proposed',
  'scope': 'Production SDK, package manager, language server, debugger, profiler, and full IDE.'},
 {'id': 'receipts',
  'status': 'partial',
  'scope': 'Execution receipts with content hashes and supported-subset verification; closed '
           'top-level schema; optional nova.receipt/0.3 trusted-base identities and explicit '
           'effect assumptions.',
  'limits': ['A hash/receipt is not proof of authorship, host honesty, scientific truth, or formal '
             'correctness.',
             'Only format, graph, module, inputs, result, digests, backends, and version-specific '
             'fields are allowed: contracts for 0.2; trustedBase, assumptions, and conditional '
             'contracts for 0.3. Unknown top-level fields are rejected with one Unknown receipt '
             "field 'x'. message per unknown field, sorted; a 0.1 receipt cannot carry contracts.",
             '0.3 trustedBase and assumptions are self-declared digest-covered metadata; marking '
             'an effectful trace step records trust in the host grant and does not verify that the '
             'external effect occurred or was honest.']},
 {'id': 'formal-verification',
  'status': 'proposed',
  'scope': 'Proposed independent proof artifacts, typed propositions, explicit assumptions, and a '
           'small trusted proof checker; design only.',
  'limits': ['No proof kernel, proof artifact checker, proof-producing compiler, or '
             'machine-checked theorem corpus is implemented.',
             'Current require/ensure contracts are runtime checks for one execution; receipts '
             'establish reproducibility, not formal proof.',
             'No proof assistant, solver, proof format, or compiler-refinement backend has been '
             'selected.',
             'A proposed JSON Schema describes only an envelope shape; it does not verify '
             'proposition typing, payload digests, assumptions, or proof validity.']},
 {'id': 'security.isolation',
  'status': 'proposed',
  'scope': 'Production-grade OS/hardware-enforced isolation and resource quotas.'},
 {'id': 'compiler.cli.wasm-build',
  'status': 'partial',
  'scope': 'Command-line source/Core Graph build driver that emits WebAssembly binaries through '
           'the existing experimental backend.',
  'executors': ['nova-build', 'wasm-backend'],
  'limits': ['Only the existing bool/i32/i64/u64 WebAssembly subset is accepted; unsupported '
             'types, operations, effects, and capabilities fail closed.',
             'This emits WebAssembly, not native CPU executables; no native compiler or linker '
             'integration is provided.']},
 {'id': 'compiler.native-aot-bootstrap',
  'status': 'partial',
  'scope': 'Experimental ahead-of-time native executable generation for a restricted i32/bool Core '
           'Graph subset via generated C11 and a host C compiler.',
  'executors': ['nova-native',
                'c11-bootstrap-backend',
                'host-c-compiler',
                'nova-conformance --backend native'],
  'limits': ['Only bool/i32 inputs, constants, checked/wrapping i32 arithmetic, i32 comparisons, '
             'and boolean operations are supported.',
             'i64/u64/f64, arrays, strings, functions, imports, loops, regions, effects, '
             'capabilities, cross-compilation, stable ABI/FFI, debug symbols, and sandboxing are '
             'unsupported.',
             'C11 is a bootstrap lowering target, not the selected permanent NOVA IR; '
             'LLVM/MLIR/Cranelift selection remains deferred.',
             'Native runtime errors are not yet the complete stable cross-backend C6 payload '
             'contract.']}]

FEATURE_BASELINE = {
    "core_graph": "v0.1-draft",
    "project_status": "experimental-prototype",
    "production_ready": False,
}

FEATURE_STATUS_DEFINITIONS = {
    "implemented": "Present in the repository and covered by tests; support may still be limited to named executors.",
    "partial": "A limited subset exists; the listed boundaries are normative for this snapshot.",
    "proposed": "Design intent only; not an implementation claim.",
    "unsupported": "The named executor must reject or report unsupported rather than claim successful verification.",
}

FEATURE_AUTHORITATIVE_DETAIL = [
    "docs/support-matrix.md",
    "docs/TYPE-OPERATION-MATRIX.md",
    "spec/NOVA-IR-v0.1.md",
    "docs/THREAT_MODEL.md",
    "docs/PROOF-ARTIFACTS-001.md",
    "docs/schemas/nova-proof-artifact-0.1.schema.json",
]

FEATURE_POLICY = [
    "A feature marked partial must retain its listed limitations in user-facing claims.",
    "A backend must reject or report unsupported when it cannot preserve required semantics.",
    "A roadmap item is not implemented merely because it appears in a design document.",
    "Update this manifest and the support matrix when implementation or executor coverage changes.",
]

_FEATURE_BACKENDS = (
    "validator",
    "interpreter",
    "python",
    "browser",
    "wasm",
    "native_c11",
)
_FEATURE_CONFORMANCE_RUN_KEYS = ("total", "passed", "unsupported", "failed")


def _feature_specs() -> list[dict[str, Any]]:
    """Return a defensive copy of the declarative feature descriptions."""
    return json.loads(json.dumps(FEATURE_SPECS, ensure_ascii=False))


def collect_feature_evidence(passports: dict[str, Any], conformance: dict[str, Any]) -> dict[str, Any]:
    """Validate live passports + conformance baseline and return manifest evidence.

    The evidence is intentionally limited to facts that can be checked from the
    live registries and the recorded compatibility baseline. It does not turn a
    declared passport or a passing conformance fixture into a semantic proof.
    """
    if not isinstance(passports, dict) or passports.get("format") != "nova.operation-passports/0.1":
        raise ValueError("passports must be a nova.operation-passports/0.1 document")
    source = passports.get("source")
    counts = passports.get("backend_operation_counts")
    operations = passports.get("operations")
    if not isinstance(source, dict) or not isinstance(counts, dict) or not isinstance(operations, list):
        raise ValueError("operation passports are missing source, counts, or operations")
    source_keys = (
        "core_operation_count",
        "browser_operation_count",
        "wasm_operation_count",
        "native_c11_operation_count",
    )
    for key in source_keys:
        value = source.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"operation passports source.{key} must be a non-negative integer")
    if len(operations) != source["core_operation_count"]:
        raise ValueError("operation passport operation count does not match source.core_operation_count")
    supported_counts: dict[str, int] = {}
    for backend in _FEATURE_BACKENDS:
        if backend not in counts:
            raise ValueError(f"operation passports are missing backend count {backend!r}")
        reported = counts[backend]
        computed = 0
        for operation in operations:
            if not isinstance(operation, dict):
                raise ValueError("operation passports contain a non-object operation")
            backends = operation.get("backends")
            entry = backends.get(backend) if isinstance(backends, dict) else None
            if isinstance(entry, dict) and entry.get("supported") is True:
                computed += 1
        if not isinstance(reported, int) or isinstance(reported, bool) or reported != computed:
            raise ValueError(
                f"operation passport backend count mismatch for {backend}: "
                f"reported {reported!r}, computed {computed}"
            )
        supported_counts[backend] = reported

    if not isinstance(conformance, dict) or conformance.get("schema") != "nova.compatibility-baseline/0.1":
        raise ValueError("conformance evidence must be a nova.compatibility-baseline/0.1 document")
    recorded = conformance.get("conformance")
    if not isinstance(recorded, dict):
        raise ValueError("conformance baseline is missing the conformance section")
    manifest = recorded.get("manifest")
    runs = recorded.get("runs")
    if not isinstance(manifest, dict) or not isinstance(runs, dict) or not runs:
        raise ValueError("conformance baseline is missing manifest or runs")
    case_count = manifest.get("case_count")
    if not isinstance(case_count, int) or isinstance(case_count, bool) or case_count <= 0:
        raise ValueError("conformance manifest case_count must be a positive integer")
    run_summary: dict[str, dict[str, int]] = {}
    for backend, run in sorted(runs.items()):
        if not isinstance(run, dict):
            raise ValueError(f"conformance run for {backend!r} must be an object")
        run_counts = run.get("counts")
        if not isinstance(run_counts, dict):
            raise ValueError(f"conformance run for {backend!r} is missing counts")
        normalized: dict[str, int] = {}
        for key in _FEATURE_CONFORMANCE_RUN_KEYS:
            value = run_counts.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"conformance run {backend!r} count {key!r} must be a non-negative integer")
            normalized[key] = value
        if normalized["total"] != case_count:
            raise ValueError(f"conformance run {backend!r} total does not match manifest case_count")
        if normalized["passed"] + normalized["unsupported"] + normalized["failed"] != normalized["total"]:
            raise ValueError(f"conformance run {backend!r} counts do not add up to total")
        run_summary[backend] = normalized
    if any(item["failed"] for item in run_summary.values()):
        raise ValueError("conformance baseline records failed cases; resolve them before generating the manifest")

    return {
        "generator": "tools/nova_feature_manifest.py",
        "operation_registry": {
            "passport_format": passports["format"],
            "core_operation_count": source["core_operation_count"],
            "browser_operation_count": source["browser_operation_count"],
            "wasm_operation_count": source["wasm_operation_count"],
            "native_c11_operation_count": source["native_c11_operation_count"],
            "supported_operation_counts": supported_counts,
        },
        "conformance": {
            "schema": conformance["schema"],
            "package_version": conformance.get("package_version"),
            "baseline_commit": conformance.get("baseline_commit"),
            "recorded_at": conformance.get("recorded_at"),
            "manifest_case_count": case_count,
            "runs": run_summary,
        },
    }


def build_feature_manifest(evidence: dict[str, Any], as_of: str = FEATURE_STATUS_AS_OF) -> dict[str, Any]:
    """Build the complete machine-readable feature/status manifest."""
    if not isinstance(as_of, str) or not as_of.strip():
        raise ValueError("as_of must be a non-empty date string")
    if not isinstance(evidence, dict) or "operation_registry" not in evidence or "conformance" not in evidence:
        raise ValueError("feature manifest requires validated operation and conformance evidence")
    features = _feature_specs()
    seen: set[str] = set()
    allowed = set(FEATURE_STATUS_DEFINITIONS)
    for feature in features:
        ident = feature.get("id")
        if not isinstance(ident, str) or not ident:
            raise ValueError("feature manifest entry is missing an id")
        if ident in seen:
            raise ValueError(f"duplicate feature manifest id: {ident}")
        seen.add(ident)
        if feature.get("status") not in allowed:
            raise ValueError(f"feature {ident} has unknown status {feature.get('status')!r}")
        if not isinstance(feature.get("scope"), str) or not feature["scope"]:
            raise ValueError(f"feature {ident} is missing a scope")
        executors = feature.get("executors")
        if executors is not None:
            if not isinstance(executors, list) or not all(isinstance(item, str) and item for item in executors):
                raise ValueError(f"feature {ident} has an invalid executors list")
    return {
        "schema": FEATURE_STATUS_FORMAT,
        "as_of": as_of,
        "project": "NOVA",
        "baseline": dict(FEATURE_BASELINE),
        "status_definitions": dict(FEATURE_STATUS_DEFINITIONS),
        "features": features,
        "evidence": json.loads(json.dumps(evidence, ensure_ascii=False, sort_keys=True)),
        "authoritative_detail": list(FEATURE_AUTHORITATIVE_DETAIL),
        "policy": list(FEATURE_POLICY),
    }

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
