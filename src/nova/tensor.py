"""Validated NOVA tensor descriptors, OBS numeric extraction, and typed operations.

This module implements the X-3 data boundary and a library-layer tensor/stream
operation surface over `nova.tensor-descriptor/0.1`. It does not register Core
operations or turn an observation archive into executable NOVA-IR.
"""
from __future__ import annotations

import math
import re
from typing import Any, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

TENSOR_FORMAT = "nova.tensor-descriptor/0.1"
ARCHIVE_FORMAT = "NOVA-OBS-ARCHIVE/0.1"
MAX_TENSOR_CELLS = 1_000_000
MAX_RANK = 4
MAX_STREAM_WORK = 20_000_000
MAX_I32 = (1 << 31) - 1
_MAX_TEXT = 256
_PATH_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")

TENSOR_OPS: dict[str, tuple[str, ...]] = {
    "core.tensor.f64.reshape": ("array", "shape"),
    "core.tensor.f64.shape": ("tensor",),
    "core.tensor.f64.flatten": ("tensor",),
    "core.tensor.f64.index": ("tensor", "indices"),
}
STREAM_OPS: dict[str, tuple[str, ...]] = {
    "core.stream.f64.window.mean": ("series", "window", "step"),
    "core.stream.f64.window.sum": ("series", "window", "step"),
}


def _fail(
    where: str,
    reason: str,
    *,
    code: str = ErrorCode.INVALID_INPUT,
    category: str = ErrorCategory.VALIDATION,
) -> None:
    raise NovaError(f"{where}: {reason}", code=code, category=category)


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
    if not isinstance(shape, list) or not 1 <= len(shape) <= MAX_RANK:
        _fail(where, f"must be a JSON array; rank must be between 1 and {MAX_RANK}")
    dims = []
    cells = 1
    for index, dim in enumerate(shape):
        if type(dim) is not int or not 1 <= dim <= MAX_TENSOR_CELLS:
            _fail(f"{where}[{index}]", "dimension must be a positive bounded integer")
        cells *= dim
        if cells > max_cells:
            _fail(where, f"cell count exceeds limit {max_cells}", code=ErrorCode.LIMIT_EXCEEDED)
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
    if not isinstance(data, list):
        _fail("descriptor.data", "must be a JSON array")
    if len(data) > max_cells:
        _fail("descriptor.data", f"length exceeds limit {max_cells}", code=ErrorCode.LIMIT_EXCEEDED)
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
        if not isinstance(source["path"], list):
            _fail("descriptor.source.path", "must be a JSON array")
        path = _validate_path(source["path"], "descriptor.source.path")
        if path[0] not in {"raw", "measurements"}:
            _fail("descriptor.source.path", "provenance path must begin with raw or measurements")
        normalized["source"] = {
            "archiveFormat": ARCHIVE_FORMAT,
            "recordId": _text(source["recordId"], "descriptor.source.recordId"),
            "path": path,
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


def _cell_count(shape: Sequence[int]) -> int:
    cells = 1
    for dim in shape:
        cells *= dim
    return cells


def _metadata(desc: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {"order": "row-major"}
    if desc is None:
        return out
    if "semantics" in desc:
        out["semantics"] = dict(desc["semantics"])
    if "source" in desc:
        out["source"] = {
            "archiveFormat": desc["source"]["archiveFormat"],
            "recordId": desc["source"]["recordId"],
            "path": list(desc["source"]["path"]),
        }
    return out


def _rank1_container(value: Any, where: str, max_cells: int) -> tuple[list[Any], dict[str, Any] | None]:
    _limit(max_cells)
    if isinstance(value, dict):
        desc = validate_descriptor(value, max_cells=max_cells)
        if len(desc["shape"]) != 1:
            _fail(where, "a rank-1 f64[] carrier or rank-1 descriptor is required")
        return desc["data"], desc
    if not isinstance(value, list):
        _fail(where, "must be a rank-1 f64[] array or a validated tensor descriptor")
    if len(value) > max_cells:
        _fail(where, f"length exceeds limit {max_cells}", code=ErrorCode.LIMIT_EXCEEDED)
    return value, None


def _finite_values(values: Sequence[Any], where: str) -> list[float]:
    return [_finite_f64(value, f"{where}[{i}]") for i, value in enumerate(values)]


def _window_params(window: Any, step: Any, where: str) -> tuple[int, int]:
    for name, value in (("window", window), ("step", step)):
        if type(value) is not int or not 1 <= value <= MAX_I32:
            _fail(f"{where}.{name}", "must be a positive i32 integer")
    return window, step


def _window_result(
    values: Sequence[float],
    window: int,
    step: int,
    *,
    mean: bool,
    max_cells: int,
    where: str,
) -> list[float]:
    length = len(values)
    if length == 0:
        _fail(where, "series must not be empty")
    if window > length:
        _fail(where, "window must not exceed series length")
    count = (length - window) // step + 1
    work = count * window
    if work > MAX_STREAM_WORK:
        _fail(
            where,
            f"window work {work} exceeds limit {MAX_STREAM_WORK}",
            code=ErrorCode.LIMIT_EXCEEDED,
            category=ErrorCategory.RESOURCE,
        )
    if count > max_cells:
        _fail(where, f"output length {count} exceeds limit {max_cells}", code=ErrorCode.LIMIT_EXCEEDED)
    divisor = float(window)
    out: list[float] = []
    for position in range(count):
        start = position * step
        try:
            total = math.fsum(values[start:start + window])
        except (OverflowError, ValueError):
            _fail(f"{where}[{position}]", "window sum is not finite",
                  code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)
        result = total / divisor if mean else total
        if not math.isfinite(result):
            _fail(f"{where}[{position}]", "window result is not finite",
                  code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)
        out.append(result)
    return out


def _window_eval(
    args: Sequence[Any],
    *,
    mean: bool,
    max_cells: int,
    where: str,
) -> list[float]:
    _limit(max_cells)
    if len(args) != 3:
        _fail(where, "expected series, window, and step")
    raw, _ = _rank1_container(args[0], f"{where}.series", max_cells)
    window, step = _window_params(args[1], args[2], where)
    values = _finite_values(raw, f"{where}.series")
    return _window_result(values, window, step, mean=mean, max_cells=max_cells, where=where)


def window_mean(
    series: Any,
    window: int,
    step: int,
    *,
    max_cells: int = MAX_TENSOR_CELLS,
) -> list[float]:
    """Return deterministic sliding-window means over a rank-1 finite f64 stream."""
    return _window_eval((series, window, step), mean=True, max_cells=max_cells, where="window_mean")


def window_sum(
    series: Any,
    window: int,
    step: int,
    *,
    max_cells: int = MAX_TENSOR_CELLS,
) -> list[float]:
    """Return deterministic sliding-window fsum sums over a rank-1 finite f64 stream."""
    return _window_eval((series, window, step), mean=False, max_cells=max_cells, where="window_sum")


def window_descriptor(
    series: Any,
    window: int,
    step: int,
    *,
    reducer: str,
    max_cells: int = MAX_TENSOR_CELLS,
) -> dict[str, Any]:
    """Return a rank-1 stream descriptor with the input's provenance and semantics."""
    _limit(max_cells)
    if not isinstance(reducer, str) or reducer not in {"mean", "sum"}:
        _fail("window_descriptor.reducer", "must be mean or sum")
    raw, desc = _rank1_container(series, "window_descriptor.series", max_cells)
    window_size, stride = _window_params(window, step, "window_descriptor")
    values = _finite_values(raw, "window_descriptor.series")
    data = _window_result(
        values, window_size, stride, mean=reducer == "mean",
        max_cells=max_cells, where="window_descriptor",
    )
    semantics: dict[str, str] = {"kind": "stream"}
    if desc is not None and "semantics" in desc:
        for key in ("label", "unit"):
            if key in desc["semantics"]:
                semantics[key] = desc["semantics"][key]
    metadata = _metadata(desc)
    metadata.pop("semantics", None)
    result = {
        "format": TENSOR_FORMAT,
        "dtype": "f64",
        "shape": [len(data)],
        "data": data,
        **metadata,
        "semantics": semantics,
    }
    return validate_descriptor(result, max_cells=max_cells)


def descriptor_from_array(
    values: Any,
    *,
    shape: Sequence[int] | None = None,
    source: dict[str, Any] | None = None,
    label: str | None = None,
    unit: str | None = None,
    kind: str | None = None,
    max_cells: int = MAX_TENSOR_CELLS,
) -> dict[str, Any]:
    """Wrap finite f64 values in a strict descriptor with optional validated provenance."""
    raw, _ = _rank1_container(values, "descriptor_from_array.data", max_cells)
    data = _finite_values(raw, "descriptor_from_array.data")
    if shape is None:
        expected = [len(data)]
    elif isinstance(shape, list):
        expected = list(shape)
    else:
        _fail("descriptor_from_array.shape", "must be a JSON array of positive integers")
    resolved_kind = kind if kind is not None else ("stream" if len(expected) == 1 else "tensor")
    semantics: dict[str, str] = {"kind": resolved_kind}
    if label is not None:
        semantics["label"] = label
    if unit is not None:
        semantics["unit"] = unit
    result: dict[str, Any] = {
        "format": TENSOR_FORMAT,
        "dtype": "f64",
        "shape": expected,
        "data": data,
        "order": "row-major",
        "semantics": semantics,
    }
    if source is not None:
        result["source"] = source
    return validate_descriptor(result, max_cells=max_cells)


def reshape(array: Any, shape: Any, *, max_cells: int = MAX_TENSOR_CELLS) -> dict[str, Any]:
    """Reinterpret a flat rank-1 f64 carrier as a row-major tensor descriptor."""
    _limit(max_cells)
    raw, desc = _rank1_container(array, "reshape.array", max_cells)
    data = _finite_values(raw, "reshape.array")
    if not isinstance(shape, list):
        _fail("reshape.shape", "must be a JSON array of positive integers")
    dims = _shape(shape, max_cells, "reshape.shape")
    if _cell_count(dims) != len(data):
        _fail("reshape", "shape product must equal array length")
    result = {
        "format": TENSOR_FORMAT,
        "dtype": "f64",
        "shape": list(dims),
        "data": data,
        **_metadata(desc),
    }
    return validate_descriptor(result, max_cells=max_cells)


def shape(descriptor: Any, *, max_cells: int = MAX_TENSOR_CELLS) -> list[int]:
    """Return a copy of the explicit shape of a validated tensor descriptor."""
    return list(validate_descriptor(descriptor, max_cells=max_cells)["shape"])


def flatten(descriptor: Any, *, max_cells: int = MAX_TENSOR_CELLS) -> list[float]:
    """Return row-major flat f64[] data from a validated tensor descriptor."""
    return list(validate_descriptor(descriptor, max_cells=max_cells)["data"])


def index(
    descriptor: Any,
    indices: Any = None,
    *more_indices: Any,
    max_cells: int = MAX_TENSOR_CELLS,
) -> float:
    """Read one element of a validated tensor descriptor by explicit integer indices."""
    desc = validate_descriptor(descriptor, max_cells=max_cells)
    dims = desc["shape"]
    if more_indices:
        tokens = [indices, *more_indices]
    elif isinstance(indices, (list, tuple)):
        tokens = list(indices)
    else:
        tokens = [indices]
    if len(tokens) != len(dims):
        _fail("index.indices", f"must contain exactly {len(dims)} integer indices")
    offset = 0
    for position, (item, dim) in enumerate(zip(tokens, dims)):
        if type(item) is not int or not 0 <= item < dim:
            _fail(f"index.indices[{position}]", f"must be an integer in [0, {dim})")
        offset = offset * dim + item
    return desc["data"][offset]


def evaluate(
    op: str,
    args: Sequence[Any],
    *,
    max_cells: int = MAX_TENSOR_CELLS,
    where: str = "tensor",
) -> Any:
    """Evaluate one reserved X-3 tensor/stream operation; reject all others fail closed."""
    _limit(max_cells)
    if not isinstance(op, str) or (op not in TENSOR_OPS and op not in STREAM_OPS):
        raise NovaError(
            f"{where}: unsupported tensor/stream operation {op!r}",
            code=ErrorCode.UNSUPPORTED_OPERATION,
            category=ErrorCategory.UNSUPPORTED,
        )
    if not isinstance(args, (list, tuple)):
        _fail(f"{where}.args", "must be a sequence")
    if op == "core.tensor.f64.reshape":
        if len(args) != 2:
            _fail(f"{where}.{op}", "expected array and shape")
        return reshape(args[0], args[1], max_cells=max_cells)
    if op == "core.tensor.f64.shape":
        if len(args) != 1:
            _fail(f"{where}.{op}", "expected one tensor")
        return shape(args[0], max_cells=max_cells)
    if op == "core.tensor.f64.flatten":
        if len(args) != 1:
            _fail(f"{where}.{op}", "expected one tensor")
        return flatten(args[0], max_cells=max_cells)
    if op == "core.tensor.f64.index":
        if len(args) < 2:
            _fail(f"{where}.{op}", "expected a tensor and indices")
        return index(args[0], *args[1:], max_cells=max_cells)
    return _window_eval(
        args, mean=op == "core.stream.f64.window.mean",
        max_cells=max_cells, where=f"{where}.{op}",
    )


__all__ = [
    "ARCHIVE_FORMAT",
    "MAX_I32",
    "MAX_RANK",
    "MAX_STREAM_WORK",
    "MAX_TENSOR_CELLS",
    "STREAM_OPS",
    "TENSOR_FORMAT",
    "TENSOR_OPS",
    "descriptor_from_array",
    "evaluate",
    "extract_numeric_path",
    "flatten",
    "index",
    "reshape",
    "shape",
    "validate_descriptor",
    "window_descriptor",
    "window_mean",
    "window_sum",
]
