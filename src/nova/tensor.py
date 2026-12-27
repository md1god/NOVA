"""Validated NOVA tensor descriptors and numeric extraction from NOVA-OBS archives.

This module implements the X-3 data boundary only. It does not register Core
operations or turn an observation archive into executable NOVA-IR.
"""
from __future__ import annotations

import math
import re
from typing import Any, Sequence

from .errors import NovaError

TENSOR_FORMAT = "nova.tensor-descriptor/0.1"
ARCHIVE_FORMAT = "NOVA-OBS-ARCHIVE/0.1"
MAX_TENSOR_CELLS = 1_000_000
MAX_RANK = 4
_MAX_TEXT = 256
_PATH_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def _fail(where: str, reason: str) -> None:
    raise NovaError(f"{where}: {reason}")


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > _MAX_TEXT:
        _fail(where, f"must be a non-empty string of at most {_MAX_TEXT} characters")
    return value


def _limit(max_cells: Any) -> None:
    """A caller may lower the cell limit of the tensor contract, never raise it."""
    if type(max_cells) is not int or not 1 <= max_cells <= MAX_TENSOR_CELLS:
        _fail("max_cells", f"must be an integer between 1 and {MAX_TENSOR_CELLS}")


def _shape(shape: Any, max_cells: int, where: str) -> tuple[int, ...]:
    _limit(max_cells)
    if not isinstance(shape, (list, tuple)) or not 1 <= len(shape) <= MAX_RANK:
        _fail(where, f"rank must be between 1 and {MAX_RANK}")
    dims = []
    cells = 1
    for index, dim in enumerate(shape):
        if type(dim) is not int or not 1 <= dim <= MAX_TENSOR_CELLS:
            _fail(f"{where}[{index}]", "dimension must be a positive bounded integer")
        cells *= dim
        if cells > max_cells:
            _fail(where, f"cell count exceeds limit {max_cells}")
        dims.append(dim)
    return tuple(dims)


def _finite_f64(value: Any, where: str) -> float:
    if type(value) not in (int, float):
        _fail(where, "must be a finite number (booleans are not numbers)")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        _fail(where, "cannot be represented as finite f64")
    if not math.isfinite(result):
        _fail(where, "must be finite")
    return result


def _validate_path(path: Any, where: str) -> list[str | int]:
    # Check the declared length before indexing. Materializing an arbitrary Sequence
    # with list(path) first would let an oversized or adversarial sequence allocate
    # without bound before the path-token limit is enforced.
    try:
        length = len(path)
    except (TypeError, OverflowError):
        _fail(where, "must contain between 1 and 32 path tokens")
    if not 1 <= length <= 32:
        _fail(where, "must contain between 1 and 32 path tokens")
    out: list[str | int] = []
    for index in range(length):
        try:
            token = path[index]
        except (IndexError, KeyError, TypeError):
            _fail(f"{where}[{index}]", "path sequence changed during validation")
        if isinstance(token, str) and token not in {"__proto__", "prototype", "constructor"} and len(token) <= _MAX_TEXT and _PATH_KEY.fullmatch(token):
            out.append(token)
        elif type(token) is int and 0 <= token <= MAX_TENSOR_CELLS:
            out.append(token)
        else:
            _fail(f"{where}[{index}]", "must be a safe object key or non-negative bounded array index")
    return out


def validate_descriptor(desc: Any, *, max_cells: int = MAX_TENSOR_CELLS) -> dict[str, Any]:
    """Validate one strict nova.tensor-descriptor/0.1 object and return a normalized copy."""
    _limit(max_cells)
    if not isinstance(desc, dict):
        _fail("descriptor", "must be an object")
    required = {"format", "dtype", "shape", "data"}
    optional = {"order", "semantics", "source"}
    if required - desc.keys() or desc.keys() - required - optional:
        _fail("descriptor", "has missing or unknown fields")
    if desc["format"] != TENSOR_FORMAT:
        _fail("descriptor.format", f"must be {TENSOR_FORMAT}")
    if desc["dtype"] != "f64":
        _fail("descriptor.dtype", "only f64 is supported")
    if not isinstance(desc["shape"], list):
        _fail("descriptor.shape", "must be a JSON array")
    shape = _shape(desc["shape"], max_cells, "descriptor.shape")
    data = desc["data"]
    if not isinstance(data, list) or len(data) > max_cells:
        _fail("descriptor.data", "must be a bounded array")
    cells = 1
    for dim in shape:
        cells *= dim
    if cells != len(data):
        _fail("descriptor", "shape product must equal data length")
    normalized: dict[str, Any] = {
        "format": TENSOR_FORMAT,
        "dtype": "f64",
        "shape": list(shape),
        "data": [_finite_f64(value, f"descriptor.data[{i}]") for i, value in enumerate(data)],
    }
    if "order" in desc:
        if desc["order"] != "row-major":
            _fail("descriptor.order", "must be row-major")
        normalized["order"] = "row-major"
    if "semantics" in desc:
        semantics = desc["semantics"]
        if not isinstance(semantics, dict) or semantics.keys() - {"kind", "label", "unit"}:
            _fail("descriptor.semantics", "has an invalid shape")
        kind = semantics.get("kind")
        if not isinstance(kind, str) or kind not in {"tensor", "stream"}:
            _fail("descriptor.semantics.kind", "must be tensor or stream")
        clean = {"kind": kind}
        for key in ("label", "unit"):
            if key in semantics:
                clean[key] = _text(semantics[key], f"descriptor.semantics.{key}")
        normalized["semantics"] = clean
    if "source" in desc:
        source = desc["source"]
        if not isinstance(source, dict) or set(source) != {"archiveFormat", "recordId", "path"}:
            _fail("descriptor.source", "must contain exactly archiveFormat, recordId, and path")
        if source["archiveFormat"] != ARCHIVE_FORMAT:
            _fail("descriptor.source.archiveFormat", f"must be {ARCHIVE_FORMAT}")
        normalized["source"] = {
            "archiveFormat": ARCHIVE_FORMAT,
            "recordId": _text(source["recordId"], "descriptor.source.recordId"),
            "path": _validate_path(source["path"], "descriptor.source.path"),
        }
    return normalized


def _flatten_nested(value: Any, shape: Sequence[int], where: str) -> list[float]:
    if not isinstance(value, list) or len(value) != shape[0]:
        _fail(where, f"array dimension does not match expected shape {list(shape)}")
    if len(shape) == 1:
        return [_finite_f64(item, f"{where}[{i}]") for i, item in enumerate(value)]
    flattened: list[float] = []
    for index, child in enumerate(value):
        flattened.extend(_flatten_nested(child, shape[1:], f"{where}[{index}]"))
    return flattened


def extract_numeric_path(
    archive: dict[str, Any],
    record_id: str,
    path: Sequence[str | int],
    expected_shape: Sequence[int],
    *,
    label: str | None = None,
    unit: str | None = None,
    max_cells: int = MAX_TENSOR_CELLS,
) -> dict[str, Any]:
    """Extract a finite numeric array from raw/measurements in a validated OBS archive.

    The archive is expected to have been read with nova.obs.read_archive. The path
    must begin with raw or measurements; no hypothesis/provenance/analysis access
    or unit inference is performed.
    """
    shape = _shape(expected_shape, max_cells, "expected_shape")
    safe_path = _validate_path(path, "path")
    if not safe_path or safe_path[0] not in {"raw", "measurements"}:
        _fail("path", "numeric extraction is restricted to raw or measurements")
    if not isinstance(archive, dict) or archive.get("format") != ARCHIVE_FORMAT:
        _fail("archive", f"must be a validated {ARCHIVE_FORMAT} object")
    records = archive.get("observations")
    if not isinstance(records, list):
        _fail("archive.observations", "must be an array")
    matches = [record for record in records
               if isinstance(record, dict) and record.get("id") == record_id]
    if len(matches) != 1:
        _fail("record_id", "must identify exactly one observation")
    current: Any = matches[0]
    for index, token in enumerate(safe_path):
        if isinstance(current, dict) and isinstance(token, str) and token in current:
            current = current[token]
        elif isinstance(current, list) and type(token) is int and token < len(current):
            current = current[token]
        else:
            _fail(f"path[{index}]", "does not resolve in the selected observation")
    data = _flatten_nested(current, shape, "selected numeric value")
    semantics: dict[str, str] = {"kind": "stream" if len(shape) == 1 else "tensor"}
    if label is not None:
        semantics["label"] = _text(label, "label")
    if unit is not None:
        semantics["unit"] = _text(unit, "unit")
    return validate_descriptor({
        "format": TENSOR_FORMAT,
        "dtype": "f64",
        "shape": list(shape),
        "data": data,
        "order": "row-major",
        "semantics": semantics,
        "source": {
            "archiveFormat": ARCHIVE_FORMAT,
            "recordId": _text(record_id, "record_id"),
            "path": safe_path,
        },
    }, max_cells=max_cells)
