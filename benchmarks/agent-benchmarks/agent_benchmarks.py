"""Agent benchmark aggregation against source-code baselines (U14-7).

This module evaluates preregistered benchmark manifests and recorded trials.
It measures token cost (input/output/total tokens), output validity,
correctness, task completion, and repair rate for a fixed candidate arm
(``nova``) and source-code baseline arm (``source``).

It is a deterministic reducer over recorded trial data: it does not call
models, authenticate records, or prove that a benchmark was executed
honestly. Raw trial records (token usage, validation results, held-out test
results, repair attempts) remain the evidence.
"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

from nova.agent_protocol import canonical_json_bytes
from nova.errors import ErrorCategory, ErrorCode, NovaError

MANIFEST_FORMAT = "nova.agent-benchmark/0.1"
TRIAL_FORMAT = "nova.agent-benchmark-trial/0.1"
REPORT_FORMAT = "nova.agent-benchmark-report/0.1"
ARMS = ("nova", "source")
BASELINE_ARM = "source"
CANDIDATE_ARM = "nova"
MAX_TASKS = 100
MAX_MODELS = 8
MAX_REPLICATES = 20
MAX_TRIALS = MAX_TASKS * MAX_MODELS * MAX_REPLICATES * len(ARMS)
MAX_TOKENS = 10**12
MAX_REPAIR_ATTEMPTS = 1000
MAX_DESCRIPTION_CHARS = 2000
MAX_TASK_DESCRIPTION_CHARS = 500

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")

_MANIFEST_FIELDS = frozenset(
    {"format", "benchmarkId", "description", "tasks", "models", "replicates"}
)
_TASK_FIELDS = frozenset({"taskId", "description"})
_TRIAL_FIELDS = frozenset(
    {
        "format",
        "trialId",
        "taskId",
        "arm",
        "model",
        "replicate",
        "tokens",
        "valid",
        "correct",
        "completed",
        "repairAttempts",
        "outputDigest",
    }
)
_TOKEN_FIELDS = frozenset({"input", "output"})
_REPORT_FIELDS = frozenset(
    {
        "format",
        "benchmarkId",
        "manifestDigest",
        "trialCount",
        "arms",
        "baselineComparison",
        "perTask",
        "limitations",
        "authenticated",
        "formal_proof",
        "digest",
    }
)

LIMITATIONS = (
    "Synthetic or recorded trial data only; no model was called by this reducer.",
    "Token counts and outcomes are self-reported by the recorded trials and are not independently audited.",
    "Held-out test correctness depends on the recorded harness; this module does not run tests.",
    "Digests bind canonical bytes only and are not signatures, authentication, or proof of task completion.",
)


def _fail(where: str, message: str) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.INVALID_INPUT,
        category=ErrorCategory.VALIDATION,
        payload={"where": where},
    )


def _gate_fail(violations: list[str]) -> None:
    raise NovaError(
        f"benchmark evaluation failed with {len(violations)} violation(s)",
        code=ErrorCode.PRECONDITION_FAILED,
        category=ErrorCategory.EXECUTION,
        payload={"violations": violations},
    )


def _require_int(value: Any, where: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        _fail(where, f"expected an integer in {minimum}..{maximum}")
    return value


def _require_bool(value: Any, where: str) -> bool:
    if type(value) is not bool:
        _fail(where, "expected a JSON boolean")
    return value


def _require_digest(value: Any, where: str) -> str:
    if type(value) is not str or not _DIGEST_RE.fullmatch(value):
        _fail(where, "expected a lowercase 64-hex SHA-256 digest")
    return value


def _require_text(value: Any, where: str, maximum: int) -> str:
    if type(value) is not str or not 1 <= len(value) <= maximum:
        _fail(where, f"expected 1..{maximum} characters")
    return value


def _check_fields(value: Any, expected: frozenset[str], where: str) -> dict[str, Any]:
    if type(value) is not dict:
        _fail(where, "expected a JSON object")
    keys = set(value)
    if keys != expected:
        missing = sorted(expected - keys)
        extra = sorted(keys - expected)
        _fail(where, f"fields mismatch; missing={missing!r} extra={extra!r}")
    return value


def make_manifest(
    benchmark_id: str,
    description: str,
    tasks: list[dict[str, str]] | tuple[dict[str, str], ...],
    models: list[str] | tuple[str, ...],
    replicates: int,
) -> dict[str, Any]:
    """Build and validate a manifest, sorting tasks and models canonically."""
    if type(tasks) not in (list, tuple) or type(models) not in (list, tuple):
        _fail("manifest", "tasks and models must be lists or tuples")
    if not 1 <= len(tasks) <= MAX_TASKS:
        _fail("tasks", f"expected 1..{MAX_TASKS} tasks")
    if not 1 <= len(models) <= MAX_MODELS:
        _fail("models", f"expected 1..{MAX_MODELS} models")
    if any(type(model) is not str for model in models):
        _fail("models", "model entries must be strings")
    if any(type(task) is not dict for task in tasks):
        _fail("tasks", "task entries must be objects")
    task_ids = [task.get("taskId") for task in tasks]
    if len(set(task_ids)) != len(task_ids):
        _fail("tasks", "duplicate taskId")
    manifest = {
        "format": MANIFEST_FORMAT,
        "benchmarkId": benchmark_id,
        "description": description,
        "tasks": sorted(copy.deepcopy(list(tasks)), key=lambda task: str(task.get("taskId"))),
        "models": sorted(set(models)),
        "replicates": replicates,
    }
    return validate_manifest(manifest)


def validate_manifest(value: Any) -> dict[str, Any]:
    """Validate a closed benchmark manifest and return a deep copy."""
    if type(value) is not dict:
        _fail("manifest", "manifest must be a JSON object")
    _check_fields(value, _MANIFEST_FIELDS, "manifest")
    if value["format"] != MANIFEST_FORMAT:
        _fail("manifest.format", f"unsupported manifest format {value['format']!r}")
    benchmark_id = value["benchmarkId"]
    if type(benchmark_id) is not str or not _ID_RE.fullmatch(benchmark_id):
        _fail("manifest.benchmarkId", "benchmarkId must match ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    _require_text(value["description"], "manifest.description", MAX_DESCRIPTION_CHARS)
    tasks = value["tasks"]
    if type(tasks) is not list or not 1 <= len(tasks) <= MAX_TASKS:
        _fail("manifest.tasks", f"tasks must be a list of 1..{MAX_TASKS} objects")
    seen_tasks: set[str] = set()
    for index, task in enumerate(tasks):
        task_where = f"manifest.tasks[{index}]"
        _check_fields(task, _TASK_FIELDS, task_where)
        task_id = task["taskId"]
        if type(task_id) is not str or not _ID_RE.fullmatch(task_id):
            _fail(f"{task_where}.taskId", "taskId must be a bounded identifier")
        if task_id in seen_tasks:
            _fail(f"{task_where}.taskId", "duplicate taskId")
        seen_tasks.add(task_id)
        _require_text(task["description"], f"{task_where}.description", MAX_TASK_DESCRIPTION_CHARS)
    if [task["taskId"] for task in tasks] != sorted(seen_tasks):
        _fail("manifest.tasks", "tasks must be sorted by taskId")
    models = value["models"]
    if type(models) is not list or not 1 <= len(models) <= MAX_MODELS:
        _fail("manifest.models", f"models must be a list of 1..{MAX_MODELS} identifiers")
    seen_models: set[str] = set()
    for index, model in enumerate(models):
        if type(model) is not str or not _MODEL_RE.fullmatch(model):
            _fail(f"manifest.models[{index}]", "model must be a bounded identifier")
        if model in seen_models:
            _fail(f"manifest.models[{index}]", "duplicate model")
        seen_models.add(model)
    if models != sorted(seen_models):
        _fail("manifest.models", "models must be sorted and unique")
    _require_int(value["replicates"], "manifest.replicates", 1, MAX_REPLICATES)
    return copy.deepcopy(value)


def manifest_digest(manifest: Any) -> str:
    validated = validate_manifest(manifest)
    return hashlib.sha256(canonical_json_bytes(validated, "benchmark manifest")).hexdigest()


def validate_trial(value: Any) -> dict[str, Any]:
    """Validate one closed recorded trial and return a deep copy."""
    if type(value) is not dict:
        _fail("trial", "trial must be a JSON object")
    _check_fields(value, _TRIAL_FIELDS, "trial")
    if value["format"] != TRIAL_FORMAT:
        _fail("trial.format", f"unsupported trial format {value['format']!r}")
    trial_id = value["trialId"]
    if type(trial_id) is not str or not _ID_RE.fullmatch(trial_id):
        _fail("trial.trialId", "trialId must be a bounded identifier")
    task_id = value["taskId"]
    if type(task_id) is not str or not _ID_RE.fullmatch(task_id):
        _fail("trial.taskId", "taskId must be a bounded identifier")
    if type(value["arm"]) is not str or value["arm"] not in ARMS:
        _fail("trial.arm", f"arm must be one of {list(ARMS)!r}")
    if type(value["model"]) is not str or not _MODEL_RE.fullmatch(value["model"]):
        _fail("trial.model", "model must be a bounded identifier")
    _require_int(value["replicate"], "trial.replicate", 1, MAX_REPLICATES)
    tokens = _check_fields(value["tokens"], _TOKEN_FIELDS, "trial.tokens")
    _require_int(tokens["input"], "trial.tokens.input", 0, MAX_TOKENS)
    _require_int(tokens["output"], "trial.tokens.output", 0, MAX_TOKENS)
    valid = _require_bool(value["valid"], "trial.valid")
    correct = _require_bool(value["correct"], "trial.correct")
    completed = _require_bool(value["completed"], "trial.completed")
    if correct and not valid:
        _fail("trial.correct", "correct must be false when valid is false")
    if completed and not (valid and correct):
        _fail("trial.completed", "completed requires valid and correct")
    _require_int(value["repairAttempts"], "trial.repairAttempts", 0, MAX_REPAIR_ATTEMPTS)
    _require_digest(value["outputDigest"], "trial.outputDigest")
    return copy.deepcopy(value)


def make_trial(
    trial_id: str,
    *,
    task_id: str,
    arm: str,
    model: str,
    replicate: int,
    input_tokens: int,
    output_tokens: int,
    valid: bool,
    correct: bool,
    completed: bool,
    repair_attempts: int,
    output_digest: str,
) -> dict[str, Any]:
    """Build and validate one trial record."""
    record = {
        "format": TRIAL_FORMAT,
        "trialId": trial_id,
        "taskId": task_id,
        "arm": arm,
        "model": model,
        "replicate": replicate,
        "tokens": {"input": input_tokens, "output": output_tokens},
        "valid": valid,
        "correct": correct,
        "completed": completed,
        "repairAttempts": repair_attempts,
        "outputDigest": output_digest,
    }
    return validate_trial(record)


def _rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 6)


def _arm_metrics(trials: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(trials)
    input_tokens = sum(trial["tokens"]["input"] for trial in trials)
    output_tokens = sum(trial["tokens"]["output"] for trial in trials)
    total_tokens = input_tokens + output_tokens
    valid = sum(1 for trial in trials if trial["valid"])
    correct = sum(1 for trial in trials if trial["correct"])
    completed = sum(1 for trial in trials if trial["completed"])
    repaired = [trial for trial in trials if trial["repairAttempts"] > 0]
    repaired_completed = sum(1 for trial in repaired if trial["completed"])
    attempts = sum(trial["repairAttempts"] for trial in trials)
    return {
        "trialCount": total,
        "tokenCost": {
            "input": input_tokens,
            "output": output_tokens,
            "total": total_tokens,
            "meanPerTrial": round(total_tokens / total, 6) if total else 0.0,
        },
        "validity": {"valid": valid, "total": total, "rate": _rate(valid, total)},
        "correctness": {"correct": correct, "total": total, "rate": _rate(correct, total)},
        "completion": {"completed": completed, "total": total, "rate": _rate(completed, total)},
        "repair": {
            "trialsWithRepair": len(repaired),
            "total": total,
            "rate": _rate(len(repaired), total),
            "attemptsTotal": attempts,
            "meanAttempts": round(attempts / total, 6) if total else 0.0,
            "successRate": _rate(repaired_completed, len(repaired)),
        },
    }


def _paired_key(trial: dict[str, Any]) -> tuple[str, str, int]:
    return (trial["taskId"], trial["model"], trial["replicate"])


def evaluate_benchmark(manifest: Any, trials: Any) -> dict[str, Any]:
    """Evaluate a complete paired benchmark matrix and return a canonical report."""
    validated_manifest = validate_manifest(manifest)
    if type(trials) is not list:
        _fail("trials", "trials must be a list")
    if len(trials) > MAX_TRIALS:
        _fail("trials", f"at most {MAX_TRIALS} trials are supported")
    task_ids = {task["taskId"] for task in validated_manifest["tasks"]}
    model_ids = set(validated_manifest["models"])
    replicates = validated_manifest["replicates"]
    validated: list[dict[str, Any]] = []
    seen_trial_ids: set[str] = set()
    seen_keys: set[tuple[str, str, int, str]] = set()
    violations: list[str] = []
    for index, item in enumerate(trials):
        trial = validate_trial(item)
        if trial["trialId"] in seen_trial_ids:
            violations.append(f"duplicate trialId {trial['trialId']!r}")
        seen_trial_ids.add(trial["trialId"])
        if trial["taskId"] not in task_ids:
            violations.append(
                f"trial {trial['trialId']!r} references unknown task {trial['taskId']!r}"
            )
        if trial["model"] not in model_ids:
            violations.append(
                f"trial {trial['trialId']!r} references unknown model {trial['model']!r}"
            )
        if not 1 <= trial["replicate"] <= replicates:
            violations.append(
                f"trial {trial['trialId']!r} replicate {trial['replicate']} is outside 1..{replicates}"
            )
        key = (trial["taskId"], trial["model"], trial["replicate"], trial["arm"])
        if key in seen_keys:
            violations.append(
                "duplicate matrix cell "
                f"task={trial['taskId']!r} model={trial['model']!r} "
                f"replicate={trial['replicate']} arm={trial['arm']!r}"
            )
        seen_keys.add(key)
        validated.append(trial)
    expected_cells = {
        (task_id, model, replicate, arm)
        for task_id in task_ids
        for model in model_ids
        for replicate in range(1, replicates + 1)
        for arm in ARMS
    }
    missing = sorted(expected_cells - seen_keys)
    for task_id, model, replicate, arm in missing:
        violations.append(
            "missing matrix cell "
            f"task={task_id!r} model={model!r} replicate={replicate} arm={arm!r}"
        )
    if violations:
        _gate_fail(violations[:200])
    validated.sort(
        key=lambda trial: (
            trial["taskId"],
            trial["model"],
            trial["replicate"],
            trial["arm"],
        )
    )
    by_arm = {
        arm: [trial for trial in validated if trial["arm"] == arm] for arm in ARMS
    }
    arm_metrics = {arm: _arm_metrics(by_arm[arm]) for arm in ARMS}
    by_key: dict[tuple[str, str, int, str], dict[str, Any]] = {
        _paired_key(trial) + (trial["arm"],): trial for trial in validated
    }
    pair_keys = sorted({_paired_key(trial) for trial in validated})
    pair_counts = {
        "tokensLower": 0,
        "tokensHigher": 0,
        "tokensEqual": 0,
        "validityBetter": 0,
        "validityWorse": 0,
        "validityEqual": 0,
        "correctnessBetter": 0,
        "correctnessWorse": 0,
        "correctnessEqual": 0,
        "completionBetter": 0,
        "completionWorse": 0,
        "completionEqual": 0,
        "repairFewer": 0,
        "repairMore": 0,
        "repairEqual": 0,
    }

    def _compare(metric: str, candidate: bool, baseline: bool) -> None:
        if candidate == baseline:
            pair_counts[f"{metric}Equal"] += 1
        elif candidate:
            pair_counts[f"{metric}Better"] += 1
        else:
            pair_counts[f"{metric}Worse"] += 1

    for key in pair_keys:
        candidate = by_key[key + (CANDIDATE_ARM,)]
        baseline = by_key[key + (BASELINE_ARM,)]
        candidate_tokens = candidate["tokens"]["input"] + candidate["tokens"]["output"]
        baseline_tokens = baseline["tokens"]["input"] + baseline["tokens"]["output"]
        if candidate_tokens < baseline_tokens:
            pair_counts["tokensLower"] += 1
        elif candidate_tokens > baseline_tokens:
            pair_counts["tokensHigher"] += 1
        else:
            pair_counts["tokensEqual"] += 1
        _compare("validity", candidate["valid"], baseline["valid"])
        _compare("correctness", candidate["correct"], baseline["correct"])
        _compare("completion", candidate["completed"], baseline["completed"])
        if candidate["repairAttempts"] < baseline["repairAttempts"]:
            pair_counts["repairFewer"] += 1
        elif candidate["repairAttempts"] > baseline["repairAttempts"]:
            pair_counts["repairMore"] += 1
        else:
            pair_counts["repairEqual"] += 1
    candidate_metrics = arm_metrics[CANDIDATE_ARM]
    baseline_metrics = arm_metrics[BASELINE_ARM]
    baseline_total = baseline_metrics["tokenCost"]["total"]
    candidate_total = candidate_metrics["tokenCost"]["total"]
    savings_fraction = (
        round((baseline_total - candidate_total) / baseline_total, 6)
        if baseline_total > 0
        else 0.0
    )
    comparison = {
        "baselineArm": BASELINE_ARM,
        "candidateArm": CANDIDATE_ARM,
        "pairs": len(pair_keys),
        "deltas": {
            "tokenCostTotal": candidate_total - baseline_total,
            "tokenCostMeanPerTrial": round(
                candidate_metrics["tokenCost"]["meanPerTrial"]
                - baseline_metrics["tokenCost"]["meanPerTrial"],
                6,
            ),
            "validityRate": round(
                candidate_metrics["validity"]["rate"] - baseline_metrics["validity"]["rate"], 6
            ),
            "correctnessRate": round(
                candidate_metrics["correctness"]["rate"]
                - baseline_metrics["correctness"]["rate"],
                6,
            ),
            "completionRate": round(
                candidate_metrics["completion"]["rate"] - baseline_metrics["completion"]["rate"],
                6,
            ),
            "repairRate": round(
                candidate_metrics["repair"]["rate"] - baseline_metrics["repair"]["rate"], 6
            ),
            "meanRepairAttempts": round(
                candidate_metrics["repair"]["meanAttempts"]
                - baseline_metrics["repair"]["meanAttempts"],
                6,
            ),
        },
        "tokenSavingsFraction": savings_fraction,
        "pairedOutcomes": pair_counts,
    }
    per_task: list[dict[str, Any]] = []
    for task in validated_manifest["tasks"]:
        task_id = task["taskId"]
        row: dict[str, Any] = {"taskId": task_id}
        for arm in ARMS:
            arm_trials = [trial for trial in by_arm[arm] if trial["taskId"] == task_id]
            row[arm] = {
                "trials": len(arm_trials),
                "completed": sum(1 for trial in arm_trials if trial["completed"]),
                "totalTokens": sum(
                    trial["tokens"]["input"] + trial["tokens"]["output"] for trial in arm_trials
                ),
                "repaired": sum(1 for trial in arm_trials if trial["repairAttempts"] > 0),
            }
        per_task.append(row)
    body = {
        "format": REPORT_FORMAT,
        "benchmarkId": validated_manifest["benchmarkId"],
        "manifestDigest": manifest_digest(validated_manifest),
        "trialCount": len(validated),
        "arms": arm_metrics,
        "baselineComparison": comparison,
        "perTask": per_task,
        "limitations": list(LIMITATIONS),
        "authenticated": False,
        "formal_proof": False,
    }
    digest = hashlib.sha256(canonical_json_bytes(body, "benchmark report")).hexdigest()
    return {**body, "digest": digest}


def validate_report(report: Any, manifest: Any | None = None) -> dict[str, Any]:
    """Validate a report's shape and digest; optionally bind it to a manifest."""
    _check_fields(report, _REPORT_FIELDS, "report")
    if report["format"] != REPORT_FORMAT:
        _fail("report.format", f"unsupported report format {report['format']!r}")
    if type(report["benchmarkId"]) is not str or not _ID_RE.fullmatch(report["benchmarkId"]):
        _fail("report.benchmarkId", "benchmarkId must be a bounded identifier")
    _require_digest(report["manifestDigest"], "report.manifestDigest")
    _require_digest(report["digest"], "report.digest")
    body = {key: value for key, value in report.items() if key != "digest"}
    expected = hashlib.sha256(canonical_json_bytes(body, "benchmark report")).hexdigest()
    if report["digest"] != expected:
        _fail("report.digest", "report digest does not match the canonical body")
    if manifest is not None:
        validated_manifest = validate_manifest(manifest)
        if report["benchmarkId"] != validated_manifest["benchmarkId"]:
            _fail("report.benchmarkId", "report benchmarkId does not match the manifest")
        if report["manifestDigest"] != manifest_digest(validated_manifest):
            _fail("report.manifestDigest", "report manifestDigest does not match the manifest")
    return copy.deepcopy(report)


def benchmark_summary() -> dict[str, Any]:
    """Return a small machine-readable summary of the benchmark contract."""
    return {
        "manifest_format": MANIFEST_FORMAT,
        "trial_format": TRIAL_FORMAT,
        "report_format": REPORT_FORMAT,
        "arms": {"candidate": CANDIDATE_ARM, "baseline": BASELINE_ARM},
        "metrics": [
            "tokenCost",
            "validity",
            "correctness",
            "completion",
            "repair",
            "baselineComparison",
        ],
        "limits": {
            "max_tasks": MAX_TASKS,
            "max_models": MAX_MODELS,
            "max_replicates": MAX_REPLICATES,
            "max_trials": MAX_TRIALS,
            "max_tokens": MAX_TOKENS,
            "max_repair_attempts": MAX_REPAIR_ATTEMPTS,
        },
        "limitations": list(LIMITATIONS),
    }
