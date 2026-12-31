"""Executable bridge between validated NOVA-OBS archives and NOVA receipts.

This is a deliberately explicit data-binding boundary. It never infers semantics,
units, hypotheses, or operations from an observation. A caller supplies a NOVA graph
and a path/shape binding for every graph input.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from typing import Any

from . import obs, tensor
from .core import NovaError, default_graph_name, load_module, validate_module
from .experiment import (
    MAX_COMPARISONS,
    canonical_digest,
    derive_finding,
    validate_experiment,
    validate_finding,
)
from .receipt import digest, make_receipt, verify_receipt

_PATH_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_FORBIDDEN = {"__proto__", "prototype", "constructor"}
MAX_BINDINGS = 256
MAX_PATH_KEY_LENGTH = 256
ARCHIVE_EXECUTION_FORMAT = "nova.archive-execution/0.1"
EXPERIMENT_RECORD_KIND = "nova-experiment"
FINDING_RECORD_KIND = "nova-experiment-finding"
FINDING_REPLAY_FORMAT = "nova.finding-replay/0.1"


def _read_archive(data: bytes) -> dict[str, Any]:
    if type(data) is not bytes:
        raise NovaError("archive_bytes must be bytes.")
    return obs.read_archive(data)


def _path_tokens(path: Any, where: str) -> list[str | int]:
    if not isinstance(path, list) or not 1 <= len(path) <= 32:
        raise NovaError(f"{where}: path must contain 1..32 tokens.")
    result: list[str | int] = []
    for index, token in enumerate(path):
        if isinstance(token, str) and len(token) <= MAX_PATH_KEY_LENGTH and token not in _FORBIDDEN and _PATH_KEY.fullmatch(token):
            result.append(token)
        elif type(token) is int and 0 <= token <= tensor.MAX_TENSOR_CELLS:
            result.append(token)
        else:
            raise NovaError(f"{where}[{index}]: unsafe path token.")
    if result[0] not in {"raw", "measurements"}:
        raise NovaError(f"{where}: archive graph bindings are restricted to raw/measurements.")
    return result


def _resolve(record: dict[str, Any], path: list[str | int], where: str) -> Any:
    current: Any = record
    for index, token in enumerate(path):
        if isinstance(current, dict) and isinstance(token, str) and token in current:
            current = current[token]
        elif isinstance(current, list) and type(token) is int and token < len(current):
            current = current[token]
        else:
            raise NovaError(f"{where}[{index}]: path does not resolve.")
    return current


def _finite_f64(value: Any, where: str) -> float:
    if type(value) not in (int, float):
        raise NovaError(f"{where}: expected finite f64.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise NovaError(f"{where}: expected finite f64.") from None
    if not math.isfinite(result):
        raise NovaError(f"{where}: expected finite f64.")
    if type(value) is int and int(result) != value:
        raise NovaError(f"{where}: integer is not exactly representable as f64.")
    return result


def _check_f64_array_source(value: Any, where: str) -> None:
    if not isinstance(value, list):
        _finite_f64(value, where)
        return
    # Keep only one iterator per nesting level; do not materialize a work item
    # and path string for every element of a wide array at once.
    stack = [(iter(enumerate(value)), where)]
    while stack:
        iterator, location = stack[-1]
        try:
            index, item = next(iterator)
        except StopIteration:
            stack.pop()
            continue
        item_location = f"{location}[{index}]"
        if isinstance(item, list):
            stack.append((iter(enumerate(item)), item_location))
        else:
            _finite_f64(item, item_location)


def _scalar(value: Any, value_type: str, where: str) -> Any:
    if value_type == "bool":
        if type(value) is not bool:
            raise NovaError(f"{where}: expected bool.")
        return value
    if value_type == "str":
        if not isinstance(value, str):
            raise NovaError(f"{where}: expected str.")
        return value
    if value_type == "f64":
        return _finite_f64(value, where)
    bounds = {
        "i32": (-(1 << 31), (1 << 31) - 1),
        "i64": (-(1 << 63), (1 << 63) - 1),
        "u64": (0, (1 << 64) - 1),
    }
    if value_type in bounds:
        low, high = bounds[value_type]
        if type(value) is not int or not low <= value <= high:
            raise NovaError(f"{where}: expected an integer in the {value_type} range.")
        return value
    raise NovaError(f"{where}: archive binding type {value_type!r} is unsupported.")


def _bound_inputs(
    archive: dict[str, Any],
    record_id: str,
    record: dict[str, Any],
    expected: dict[str, str],
    bindings: Any,
) -> dict[str, Any]:
    if not isinstance(bindings, dict) or len(bindings) > MAX_BINDINGS:
        raise NovaError(f"bindings must be an object with at most {MAX_BINDINGS} entries.")
    if set(bindings) != set(expected):
        raise NovaError("bindings must name every graph input exactly once.")
    inputs: dict[str, Any] = {}
    for name, value_type in expected.items():
        binding = bindings[name]
        if not isinstance(binding, dict) or binding.keys() - {"path", "shape"} or "path" not in binding:
            raise NovaError(f"binding {name!r} must contain path and optional shape only.")
        path = _path_tokens(binding["path"], f"binding {name}.path")
        if value_type == "f64[]":
            if set(binding) != {"path", "shape"} or not isinstance(binding["shape"], list):
                raise NovaError(f"binding {name!r}: f64[] requires an explicit JSON shape.")
            source_value = _resolve(record, path, f"binding {name}")
            _check_f64_array_source(source_value, f"binding {name}")
            descriptor = tensor.extract_numeric_path(
                archive, record_id, path, binding["shape"], max_cells=tensor.MAX_TENSOR_CELLS
            )
            inputs[name] = descriptor["data"]
        else:
            if "shape" in binding:
                raise NovaError(f"binding {name!r}: shape is only valid for f64[] inputs.")
            inputs[name] = _scalar(_resolve(record, path, f"binding {name}"), value_type,
                                   f"binding {name}")
    return inputs


def execute_archive_graph(
    archive_bytes: bytes,
    module_source: Any,
    record_id: str,
    bindings: dict[str, Any],
    graph_name: str | None = None,
) -> dict[str, Any]:
    """Bind one validated observation to a graph and return a source-provenance envelope.

    bindings maps each graph input name to {"path": [...]} for scalar inputs or
    {"path": [...], "shape": [...]} for f64[] inputs. Paths must begin at raw or
    measurements. No implicit unit conversion, reshaping, or semantic inference occurs.
    """
    archive = _read_archive(archive_bytes)
    if not isinstance(record_id, str) or not record_id:
        raise NovaError("record_id must be a non-empty string.")
    records = [item for item in archive["observations"] if item["id"] == record_id]
    if len(records) != 1:
        raise NovaError("record_id must identify exactly one observation.")
    module = load_module(module_source)
    validate_module(module)
    names = [graph["name"] for graph in module["graphs"]]
    selected = default_graph_name(names) if graph_name is None else graph_name
    graphs = [graph for graph in module["graphs"] if graph["name"] == selected]
    if len(graphs) != 1:
        raise NovaError(f"Unknown graph {selected!r}.")
    input_nodes = [node for node in graphs[0]["nodes"] if node["op"] == "core.input"]
    expected = {node["id"]: node["outputs"]["value"] for node in input_nodes}
    inputs = _bound_inputs(archive, record_id, records[0], expected, bindings)
    receipt = make_receipt(module, selected, inputs)
    problems = verify_receipt(receipt)
    if problems:
        raise NovaError("Generated receipt did not verify: " + "; ".join(problems[:4]))
    source = {
        "archiveSha256": hashlib.sha256(archive_bytes).hexdigest(),
        "recordId": record_id,
        "bindings": copy.deepcopy(bindings),
    }
    return {
        "format": ARCHIVE_EXECUTION_FORMAT,
        "receipt": receipt,
        "source": source,
        "digest": digest({"receipt": receipt, "source": source}),
    }


def receipt_to_archive(
    archive_bytes: bytes,
    execution: dict[str, Any],
    title: str,
    exported_at: str,
) -> bytes:
    """Append a verified receipt as an NOVA-OBS/0.1 analysis record.

    The receipt is stored as data under analysis; the archive compatibility flag remains
    false. A receipt proves reproducibility, not truth, authorship, or hypothesis validity.
    """
    archive = _read_archive(archive_bytes)
    if not isinstance(title, str) or not title.strip():
        raise NovaError("title must be a non-empty string.")
    if not isinstance(exported_at, str) or not exported_at.strip():
        raise NovaError("exported_at must be a non-empty string.")
    if not isinstance(execution, dict) or set(execution) != {"format", "receipt", "source", "digest"}:
        raise NovaError("execution must be a closed nova.archive-execution/0.1 object.")
    if execution["format"] != ARCHIVE_EXECUTION_FORMAT:
        raise NovaError(f"execution.format must be {ARCHIVE_EXECUTION_FORMAT!r}.")
    source = execution["source"]
    if not isinstance(source, dict) or set(source) != {"archiveSha256", "recordId", "bindings"}:
        raise NovaError("execution.source has an invalid shape.")
    if (not isinstance(source["archiveSha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", source["archiveSha256"])):
        raise NovaError("execution.source.archiveSha256 must be lowercase SHA-256 hex.")
    if not isinstance(source["recordId"], str) or not source["recordId"]:
        raise NovaError("execution.source.recordId must be non-empty.")
    if not isinstance(source["bindings"], dict):
        raise NovaError("execution.source.bindings must be an object.")
    if source["archiveSha256"] != hashlib.sha256(archive_bytes).hexdigest():
        raise NovaError("execution source archive digest does not match archive_bytes.")
    if not any(record["id"] == source["recordId"] for record in archive["observations"]):
        raise NovaError("execution source record is not present in archive_bytes.")
    receipt = execution["receipt"]
    problems = verify_receipt(receipt)
    if problems:
        raise NovaError("Refusing to export an unverified receipt: " + "; ".join(problems[:4]))
    module = load_module(receipt["module"])
    validate_module(module)
    selected = receipt["graph"]
    graph = next((item for item in module["graphs"] if item["name"] == selected), None)
    if graph is None:
        raise NovaError("receipt graph is not present in its module.")
    expected = {node["id"]: node["outputs"]["value"]
                for node in graph["nodes"] if node["op"] == "core.input"}
    source_records = [item for item in archive["observations"] if item["id"] == source["recordId"]]
    if len(source_records) != 1:
        raise NovaError("execution source record must identify exactly one observation.")
    rebound = _bound_inputs(archive, source["recordId"], source_records[0], expected, source["bindings"])
    if digest(rebound) != digest(receipt["inputs"]):
        raise NovaError("execution bindings do not reproduce the receipt inputs from the source archive.")
    execution_digest = digest({"receipt": receipt, "source": source})
    if execution.get("digest") != execution_digest:
        raise NovaError("execution digest does not match receipt and source metadata.")
    receipt_digest = digest(receipt)
    record_id = "nova-execution-" + execution_digest[:32]
    if any(record["id"] == record_id for record in archive["observations"]):
        raise NovaError("This receipt is already present in the archive.")
    module_digest = receipt.get("digests", {}).get("module")
    record = {
        "id": record_id,
        "format": obs.RECORD_FORMAT,
        "kind": "nova-execution-receipt",
        "modality": ["nova-execution"],
        "title": title,
        "observedAt": exported_at,
        "source": {"type": "NOVA Core Graph execution"},
        "conditions": {},
        "raw": {},
        "measurements": {},
        "hypothesis": None,
        "analysis": {"receipt": receipt, "archiveBinding": source},
        "references": [],
        "tags": ["nova-execution"],
        "limitations": [
            "Receipt verification establishes reproducibility under the recorded NOVA executors, not truth or authorship.",
            "The execution envelope digest is unkeyed integrity metadata, not a signature or proof of source authenticity."
        ],
        "provenance": {
            "receiptDigest": receipt_digest,
            "executionDigest": execution_digest,
            "archiveSha256": source["archiveSha256"],
            "sourceRecordId": source["recordId"],
            "bindingDigest": digest(source["bindings"]),
            "moduleDigest": module_digest,
            "graph": receipt["graph"],
        },
    }
    result = copy.deepcopy(archive)
    result["observations"].append(record)
    result["recordCount"] = len(result["observations"])
    result["exportedAt"] = exported_at
    try:
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError):
        raise NovaError("Resulting archive is not valid finite JSON.") from None
    _read_archive(encoded)
    return encoded


def replay_archive_execution(archive_bytes: bytes, execution_record_id: str) -> dict[str, Any]:
    """Re-execute an archived NOVA receipt using only its containing archive.

    The exported record carries the module, exact inputs, original observation id and
    explicit bindings. Replay re-resolves those bindings against the archived observation,
    recreates the receipt, and checks the receipt/source digest chain. The original
    pre-export archive bytes are not embedded, so their historical archiveSha256 is
    retained as provenance but cannot be independently recomputed after export.
    """
    archive = _read_archive(archive_bytes)
    if not isinstance(execution_record_id, str) or not execution_record_id:
        raise NovaError("execution_record_id must be a non-empty string.")
    matches = [item for item in archive["observations"] if item["id"] == execution_record_id]
    if len(matches) != 1:
        raise NovaError("execution_record_id must identify exactly one archive record.")
    record = matches[0]
    if record.get("kind") != "nova-execution-receipt":
        raise NovaError("archive record is not a NOVA execution receipt.")
    analysis = record.get("analysis")
    if not isinstance(analysis, dict) or set(analysis) != {"receipt", "archiveBinding"}:
        raise NovaError("archived execution analysis is missing receipt or archiveBinding.")
    receipt, source = analysis["receipt"], analysis["archiveBinding"]
    if not isinstance(source, dict) or set(source) != {"archiveSha256", "recordId", "bindings"}:
        raise NovaError("archived execution archiveBinding has missing or unknown fields.")
    if (not isinstance(source["archiveSha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", source["archiveSha256"])):
        raise NovaError("archived execution archiveSha256 is invalid.")
    if not isinstance(source["recordId"], str) or not source["recordId"]:
        raise NovaError("archived execution source recordId is missing.")
    if not isinstance(source["bindings"], dict):
        raise NovaError("archived execution bindings are missing.")
    source_records = [item for item in archive["observations"] if item["id"] == source["recordId"]]
    if len(source_records) != 1:
        raise NovaError("archived execution source record must identify exactly one observation.")
    problems = verify_receipt(receipt)
    if problems:
        raise NovaError("Archived receipt did not verify: " + "; ".join(problems[:4]))
    module = load_module(receipt["module"])
    validate_module(module)
    graph_name = receipt["graph"]
    graph = next((item for item in module["graphs"] if item["name"] == graph_name), None)
    if graph is None:
        raise NovaError("Archived receipt graph is not present in its module.")
    expected = {node["id"]: node["outputs"]["value"]
                for node in graph["nodes"] if node["op"] == "core.input"}
    inputs = _bound_inputs(archive, source["recordId"], source_records[0], expected, source["bindings"])
    if digest(inputs) != digest(receipt["inputs"]):
        raise NovaError("Archived bindings do not reproduce the receipt inputs.")
    reproduced = make_receipt(module, graph_name, inputs)
    if reproduced != receipt:
        raise NovaError("Re-execution did not reproduce the archived receipt exactly.")
    execution_digest = digest({"receipt": receipt, "source": source})
    provenance = record.get("provenance")
    expected_provenance = {
        "receiptDigest": digest(receipt),
        "executionDigest": execution_digest,
        "archiveSha256": source["archiveSha256"],
        "sourceRecordId": source["recordId"],
        "bindingDigest": digest(source["bindings"]),
        "moduleDigest": receipt.get("digests", {}).get("module"),
        "graph": graph_name,
    }
    if not isinstance(provenance, dict) or any(provenance.get(k) != v for k, v in expected_provenance.items()):
        raise NovaError("Archived execution provenance digest chain does not match.")
    return {
        "format": ARCHIVE_EXECUTION_FORMAT,
        "receipt": reproduced,
        "source": copy.deepcopy(source),
        "digest": execution_digest,
    }


def _result_path_tokens(path: Any, where: str) -> list[str | int]:
    if not isinstance(path, list) or not 1 <= len(path) <= 32:
        raise NovaError(f"{where}: path must contain 1..32 tokens.")
    result: list[str | int] = []
    for index, token in enumerate(path):
        if isinstance(token, str) and len(token) <= MAX_PATH_KEY_LENGTH and token not in _FORBIDDEN and _PATH_KEY.fullmatch(token):
            result.append(token)
        elif type(token) is int and 0 <= token <= tensor.MAX_TENSOR_CELLS:
            result.append(token)
        else:
            raise NovaError(f"{where}[{index}]: unsafe path token.")
    return result


# Operations whose output is a raw (uncorrected) p-value, and the inputs that carry the data.
_P_VALUE_OPS = {
    "core.stats.permutation_test.mean_diff": ("x", "y"),
    "core.stats.permutation_test.corr": ("x", "y"),
    "core.stats.permutation_test.spearman": ("x", "y"),
    "core.stats.scan.corr.p": ("target", "matrix"),
    "core.stats.scan.spearman.p": ("target", "matrix"),
    "core.stats.fisher_exact": ("a", "b", "c", "d"),
    "core.stats.chi_square": ("a", "b", "c", "d"),
}


def observation_data_digest(record: dict[str, Any]) -> str:
    """The value an experiment's data[].sha256 must have for this observation record."""
    return digest({"raw": record["raw"], "measurements": record["measurements"]})


def _check_evidence(archive: dict[str, Any], experiment: dict[str, Any], record_id: str,
                    receipt: dict[str, Any], path: list[str | int], where: str
                    ) -> tuple[str, tuple[str | int, ...]]:
    """Validate evidence and return its canonical producer identity and selectors."""
    records = {item["id"]: item for item in archive["observations"]}
    source_id = records[record_id]["analysis"]["archiveBinding"]["recordId"]
    declared = {item["id"]: item["sha256"] for item in experiment["data"]}
    if declared.get(source_id) != observation_data_digest(records[source_id]):
        raise NovaError(f"{where}: the source observation is not the preregistered data.")
    graph = next(g for g in receipt["module"]["graphs"] if g["name"] == receipt["graph"])
    nodes = {node["id"]: node for node in graph["nodes"]}
    ref = graph["outputs"].get(path[0]) if isinstance(path[0], str) else None
    test = nodes.get(ref.split(".", 1)[0]) if ref else None
    if test is None or test["op"] not in _P_VALUE_OPS:
        raise NovaError(f"{where}: the value is not the p-value of a statistics test.")
    producer_id = test["id"]
    producer = lambda name: nodes[test["inputs"][name].split(".", 1)[0]]
    if any(producer(name)["op"] != "core.input" for name in _P_VALUE_OPS[test["op"]]):
        raise NovaError(f"{where}: test data must be bound from the archived observation.")
    for name in ("permutations", "seed"):
        planned = experiment["preregistration"].get(name)
        if name not in test["inputs"] or planned is None:
            continue
        node = producer(name)
        if node["op"] != "core.const" or node["attributes"]["value"] != planned:
            raise NovaError(f"{where}: {name} differs from the preregistration.")
    # The first path token selects a graph output name, not a distinct test.
    # Different aliases may point to the same producer; later tokens select an
    # element (for example a separate scan column) and remain part of identity.
    return producer_id, tuple(path[1:])


def _finding_bindings(experiment: dict[str, Any], bindings: Any) -> dict[str, Any]:
    expected = [item["id"] for item in experiment["family"]["comparisons"]]
    if not isinstance(bindings, dict) or len(bindings) > MAX_COMPARISONS:
        raise NovaError(f"evidenceBindings must be an object with at most {MAX_COMPARISONS} entries.")
    if len(bindings) != len(expected) or set(bindings) != set(expected):
        raise NovaError("evidenceBindings must name every declared comparison exactly once.")
    normalized: dict[str, Any] = {}
    for ident in expected:
        binding = bindings[ident]
        if not isinstance(binding, dict) or set(binding) != {"recordId", "path"}:
            raise NovaError(f"evidenceBindings[{ident!r}] must contain recordId and path only.")
        record_id = binding["recordId"]
        if not isinstance(record_id, str) or not record_id:
            raise NovaError(f"evidenceBindings[{ident!r}].recordId must be a non-empty string.")
        normalized[ident] = {
            "recordId": record_id,
            "path": _result_path_tokens(binding["path"], f"evidenceBindings[{ident!r}].path"),
        }
    return normalized


def _result_probability(result: Any, path: list[str | int], where: str) -> float:
    current = result
    for index, token in enumerate(path):
        if isinstance(current, dict) and isinstance(token, str) and token in current:
            current = current[token]
        elif isinstance(current, list) and type(token) is int and token < len(current):
            current = current[token]
        else:
            raise NovaError(f"{where}[{index}]: receipt result path does not resolve.")
    if type(current) not in (int, float):
        raise NovaError(f"{where}: receipt result at path must be a probability.")
    try:
        number = float(current)
    except OverflowError:
        raise NovaError(f"{where}: receipt result at path must be a probability.") from None
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise NovaError(f"{where}: receipt result at path must be a probability.")
    return number


def _reproduce_finding(
    archive_bytes: bytes,
    experiment: dict[str, Any],
    bindings: Any,
) -> tuple[dict[str, Any], dict[str, Any]]:
    normalized = _finding_bindings(experiment, bindings)
    expected = [item["id"] for item in experiment["family"]["comparisons"]]
    receipts: dict[str, Any] = {}
    p_values: dict[str, float] = {}
    archive = _read_archive(archive_bytes)
    used: set[tuple[str, str, tuple[str | int, ...]]] = set()
    for ident in expected:
        binding = normalized[ident]
        record_id = binding["recordId"]
        if record_id not in receipts:
            replayed = replay_archive_execution(archive_bytes, record_id)
            receipts[record_id] = replayed["receipt"]
        where = f"evidenceBindings[{ident!r}]"
        p_values[ident] = _result_probability(
            receipts[record_id]["result"], binding["path"], f"{where}.path",
        )
        producer_id, selectors = _check_evidence(
            archive, experiment, record_id, receipts[record_id], binding["path"], where
        )
        key = (record_id, producer_id, selectors)
        if key in used:
            raise NovaError(f"{where}: one test result cannot serve two comparisons.")
        used.add(key)
    return derive_finding(experiment, p_values), normalized


def _experiment_record(experiment: dict[str, Any], exported_at: str) -> dict[str, Any]:
    experiment_digest = canonical_digest(experiment)
    return {
        "id": "nova-experiment-" + experiment_digest[:32],
        "format": obs.RECORD_FORMAT,
        "kind": EXPERIMENT_RECORD_KIND,
        "modality": ["nova-experiment"],
        "title": "Preregistered experiment " + experiment["experimentId"],
        "observedAt": exported_at,
        "source": {"type": "NOVA preregistered experiment"},
        "conditions": {},
        "raw": {},
        "measurements": {},
        "hypothesis": None,
        "analysis": {"experiment": copy.deepcopy(experiment)},
        "references": [],
        "tags": ["nova-experiment"],
        "limitations": [
            "The experiment document is preregistered data, not proof that its hypothesis is true.",
            "The archive compatibility flag remains false; this record is not executable NOVA-IR.",
        ],
        "provenance": {"experimentDigest": experiment_digest},
    }


def _finding_record_id(experiment: dict[str, Any], finding: dict[str, Any],
                       bindings: dict[str, Any]) -> str:
    payload = {
        "experimentDigest": canonical_digest(experiment),
        "finding": finding,
        "evidenceBindings": bindings,
    }
    return "nova-finding-" + canonical_digest(payload)[:32]


def finding_to_archive(
    archive_bytes: bytes,
    experiment: dict[str, Any],
    finding: dict[str, Any],
    evidence_bindings: dict[str, Any],
    title: str,
    exported_at: str,
) -> bytes:
    """Append a reproducible Finding and its preregistered experiment to an archive."""
    archive = _read_archive(archive_bytes)
    if not isinstance(title, str) or not title.strip():
        raise NovaError("title must be a non-empty string.")
    if not isinstance(exported_at, str) or not exported_at.strip():
        raise NovaError("exported_at must be a non-empty string.")
    validate_experiment(experiment)
    validate_finding(finding, experiment)
    if finding["status"] not in {"supported", "inconclusive"}:
        raise NovaError("Only supported or inconclusive Findings can be replayed from archived evidence.")
    reproduced, normalized = _reproduce_finding(archive_bytes, experiment, evidence_bindings)
    if canonical_digest(reproduced) != canonical_digest(finding):
        raise NovaError("Supplied Finding is not the Finding reproduced by the archived receipts.")
    experiment_digest = canonical_digest(experiment)
    experiment_record = _experiment_record(experiment, exported_at)
    experiment_record_id = experiment_record["id"]
    existing_experiments = [
        item for item in archive["observations"] if item["id"] == experiment_record_id
    ]
    if existing_experiments:
        existing = existing_experiments[0]
        analysis = existing.get("analysis")
        provenance = existing.get("provenance")
        if (existing.get("kind") != EXPERIMENT_RECORD_KIND
                or not isinstance(analysis, dict) or set(analysis) != {"experiment"}
                or not isinstance(provenance, dict)
                or provenance.get("experimentDigest") != experiment_digest):
            raise NovaError("Archived experiment record does not match the supplied experiment.")
        try:
            stored = validate_experiment(analysis["experiment"])
        except NovaError:
            raise NovaError("Archived experiment record is invalid.") from None
        if canonical_digest(stored) != experiment_digest:
            raise NovaError("Archived experiment record does not match the supplied experiment.")
    finding_digest = canonical_digest(finding)
    bindings_digest = digest(normalized)
    record_id = _finding_record_id(experiment, finding, normalized)
    if any(item["id"] == record_id for item in archive["observations"]):
        raise NovaError("This finding is already present in the archive.")
    finding_record = {
        "id": record_id,
        "format": obs.RECORD_FORMAT,
        "kind": FINDING_RECORD_KIND,
        "modality": ["nova-finding"],
        "title": title,
        "observedAt": exported_at,
        "source": {"type": "NOVA Finding replay"},
        "conditions": {},
        "raw": {},
        "measurements": {},
        "hypothesis": None,
        "analysis": {
            "experimentRecordId": experiment_record_id,
            "experimentDigest": experiment_digest,
            "finding": copy.deepcopy(finding),
            "evidenceBindings": copy.deepcopy(normalized),
        },
        "references": [],
        "tags": ["nova-experiment-finding"],
        "limitations": [
            "Finding replay reproduces the archived Finding from archived receipts under the recorded NOVA executors; it does not prove truth or authorship.",
            "Supported/inconclusive status is derived from the preregistered alpha and recomputed corrected p-values; no significant result does not refute a hypothesis.",
            "The archive digest is unkeyed integrity metadata, not a signature.",
        ],
        "provenance": {
            "findingDigest": finding_digest,
            "experimentDigest": experiment_digest,
            "experimentRecordId": experiment_record_id,
            "evidenceBindingsDigest": bindings_digest,
        },
    }
    result = copy.deepcopy(archive)
    if not existing_experiments:
        result["observations"].append(experiment_record)
    result["observations"].append(finding_record)
    result["recordCount"] = len(result["observations"])
    result["exportedAt"] = exported_at
    try:
        encoded = json.dumps(
            result, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise NovaError("Resulting archive is not valid finite JSON.") from None
    _read_archive(encoded)
    return encoded


def replay_archive_finding(archive_bytes: bytes, finding_record_id: str) -> dict[str, Any]:
    """Reproduce an archived Finding from its archive and archived execution receipts."""
    archive = _read_archive(archive_bytes)
    if not isinstance(finding_record_id, str) or not finding_record_id:
        raise NovaError("finding_record_id must be a non-empty string.")
    matches = [item for item in archive["observations"] if item["id"] == finding_record_id]
    if len(matches) != 1:
        raise NovaError("finding_record_id must identify exactly one archive record.")
    record = matches[0]
    if record.get("kind") != FINDING_RECORD_KIND:
        raise NovaError("archive record is not a NOVA finding.")
    analysis = record.get("analysis")
    if (not isinstance(analysis, dict)
            or set(analysis) != {"experimentRecordId", "experimentDigest", "finding",
                                 "evidenceBindings"}):
        raise NovaError("archived finding analysis has missing or unknown fields.")
    experiment_record_id = analysis["experimentRecordId"]
    experiment_digest = analysis["experimentDigest"]
    if not isinstance(experiment_record_id, str) or not experiment_record_id:
        raise NovaError("archived finding experimentRecordId is missing.")
    if (not isinstance(experiment_digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", experiment_digest)):
        raise NovaError("archived finding experimentDigest is invalid.")
    experiment_matches = [
        item for item in archive["observations"] if item["id"] == experiment_record_id
    ]
    if len(experiment_matches) != 1:
        raise NovaError("archived finding must reference exactly one experiment record.")
    experiment_record = experiment_matches[0]
    if experiment_record.get("kind") != EXPERIMENT_RECORD_KIND:
        raise NovaError("archived finding experiment record has the wrong kind.")
    experiment_analysis = experiment_record.get("analysis")
    if (not isinstance(experiment_analysis, dict)
            or set(experiment_analysis) != {"experiment"}):
        raise NovaError("archived experiment analysis has missing or unknown fields.")
    experiment = experiment_analysis["experiment"]
    validate_experiment(experiment)
    if canonical_digest(experiment) != experiment_digest:
        raise NovaError("Archived experiment digest does not match the experiment record.")
    experiment_provenance = experiment_record.get("provenance")
    if (not isinstance(experiment_provenance, dict)
            or experiment_provenance.get("experimentDigest") != experiment_digest):
        raise NovaError("Archived experiment provenance does not match the experiment record.")
    finding = analysis["finding"]
    validate_finding(finding, experiment)
    if finding["status"] not in {"supported", "inconclusive"} or not isinstance(finding["evidence"], dict):
        raise NovaError("Replay requires a supported or inconclusive Finding with evidence.")
    reproduced, normalized = _reproduce_finding(
        archive_bytes, experiment, analysis["evidenceBindings"],
    )
    if canonical_digest(reproduced) != canonical_digest(finding):
        raise NovaError("Replayed Finding is not identical to the archived Finding.")
    expected_provenance = {
        "findingDigest": canonical_digest(finding),
        "experimentDigest": experiment_digest,
        "experimentRecordId": experiment_record_id,
        "evidenceBindingsDigest": digest(normalized),
    }
    provenance = record.get("provenance")
    if (not isinstance(provenance, dict)
            or any(provenance.get(key) != value
                   for key, value in expected_provenance.items())):
        raise NovaError("Archived finding provenance digest chain does not match.")
    return {
        "format": FINDING_REPLAY_FORMAT,
        "finding": reproduced,
        "experiment": copy.deepcopy(experiment),
        "recordId": finding_record_id,
        "digest": canonical_digest(reproduced),
    }
