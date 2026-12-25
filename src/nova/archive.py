"""Executable bridge between validated NOVA-OBS archives and NOVA receipts.

This is a deliberately explicit data-binding boundary. It never infers semantics,
units, hypotheses, or operations from an observation. A caller supplies a NOVA graph
and a path/shape binding for every graph input.
"""
from __future__ import annotations

import copy
import json
import math
import re
from typing import Any

from . import obs, tensor
from .core import NovaError, default_graph_name, load_module, validate_module
from .receipt import digest, make_receipt, verify_receipt

_PATH_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_FORBIDDEN = {"__proto__", "prototype", "constructor"}
MAX_BINDINGS = 256


def _read_archive(data: bytes) -> dict[str, Any]:
    if type(data) is not bytes:
        raise NovaError("archive_bytes must be bytes.")
    return obs.read_archive(data)


def _path_tokens(path: Any, where: str) -> list[str | int]:
    if not isinstance(path, list) or not 1 <= len(path) <= 32:
        raise NovaError(f"{where}: path must contain 1..32 tokens.")
    result: list[str | int] = []
    for index, token in enumerate(path):
        if isinstance(token, str) and token not in _FORBIDDEN and _PATH_KEY.fullmatch(token):
            result.append(token)
        elif type(token) is int and 0 <= token <= tensor.MAX_TENSOR_CELLS:
            result.append(token)
        else:
            raise NovaError(f"{where}[{index}]: unsafe path token.")
    if result[0] not in {"raw", "measurements"}:
        raise NovaError(f"{where}: archive graph bindings are restricted to raw/measurements.");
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
        if type(value) not in (int, float):
            raise NovaError(f"{where}: expected finite f64.")
        result = float(value)
        if not math.isfinite(result):
            raise NovaError(f"{where}: expected finite f64.")
        return result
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


def execute_archive_graph(
    archive_bytes: bytes,
    module_source: Any,
    record_id: str,
    bindings: dict[str, Any],
    graph_name: str | None = None,
) -> dict[str, Any]:
    """Bind one validated observation to an explicit NOVA graph and return a verified receipt.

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
            descriptor = tensor.extract_numeric_path(
                archive, record_id, path, binding["shape"], max_cells=tensor.MAX_TENSOR_CELLS
            )
            inputs[name] = descriptor["data"]
        else:
            if "shape" in binding:
                raise NovaError(f"binding {name!r}: shape is only valid for f64[] inputs.")
            inputs[name] = _scalar(_resolve(records[0], path, f"binding {name}"), value_type,
                                   f"binding {name}")
    receipt = make_receipt(module, selected, inputs)
    problems = verify_receipt(receipt)
    if problems:
        raise NovaError("Generated receipt did not verify: " + "; ".join(problems[:4]))
    return receipt


def receipt_to_archive(
    archive_bytes: bytes,
    receipt: dict[str, Any],
    title: str,
    exported_at: str,
) -> bytes:
    """Append a verified receipt as an NOVA-OBS/0.1 analysis record.

    The receipt is stored as data under analysis; the archive compatibility flag remains
    false. A receipt proves reproducibility, not truth, authorship, or hypothesis validity.
    """
    archive = obs.read_archive(archive_bytes)
    if not isinstance(title, str) or not title.strip():
        raise NovaError("title must be a non-empty string.")
    if not isinstance(exported_at, str) or not exported_at.strip():
        raise NovaError("exported_at must be a non-empty string.")
    problems = verify_receipt(receipt)
    if problems:
        raise NovaError("Refusing to export an unverified receipt: " + "; ".join(problems[:4]))
    receipt_digest = digest(receipt)
    record_id = "nova-execution-" + receipt_digest[:32]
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
        "analysis": {"receipt": receipt},
        "references": [],
        "tags": ["nova-execution"],
        "limitations": [
            "Receipt verification establishes reproducibility under the recorded NOVA executors, not truth or authorship."
        ],
        "provenance": {
            "receiptDigest": receipt_digest,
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
