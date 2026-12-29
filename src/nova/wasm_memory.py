"""Bounded wasm32 linear-memory planning and f64[] wire-format primitives.

This module defines the host-side safety boundary for a future WASM array ABI.
It does not enable arrays in src/nova/wasm.py by itself: the backend continues
to reject f64[] and matrix operations until lowering and differential tests land.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Mapping, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

WASM_PAGE_BYTES = 65_536
WASM32_ADDRESS_BYTES = 1 << 32
MAX_LINEAR_MEMORY_BYTES = 64 * 1024 * 1024
DEFAULT_MAX_ARRAY_LENGTH = 1_000_000
_NULL_GUARD_BYTES = 16
_F64_BYTES = 8


def _invalid(where: str, message: str, *, limit: bool = False) -> NovaError:
    return NovaError(
        f"{where}: {message}",
        code=ErrorCode.LIMIT_EXCEEDED if limit else ErrorCode.INVALID_INPUT,
        category=ErrorCategory.RESOURCE if limit else ErrorCategory.VALIDATION,
    )


def validate_memory_size(memory_bytes: int, *, max_memory_bytes: int = MAX_LINEAR_MEMORY_BYTES) -> int:
    """Validate a wasm32 memory byte size; require whole 64-KiB pages."""
    if type(max_memory_bytes) is not int or not WASM_PAGE_BYTES <= max_memory_bytes <= MAX_LINEAR_MEMORY_BYTES:
        raise _invalid("max_memory_bytes", f"must be a page-aligned size between {WASM_PAGE_BYTES} and {MAX_LINEAR_MEMORY_BYTES}")
    if max_memory_bytes % WASM_PAGE_BYTES:
        raise _invalid("max_memory_bytes", "must be a multiple of the 64-KiB WASM page size")
    if type(memory_bytes) is not int or not WASM_PAGE_BYTES <= memory_bytes <= max_memory_bytes:
        raise _invalid("memory_bytes", f"must be between one page and the configured limit {max_memory_bytes}", limit=True)
    if memory_bytes % WASM_PAGE_BYTES:
        raise _invalid("memory_bytes", "must be a multiple of the 64-KiB WASM page size")
    if memory_bytes > WASM32_ADDRESS_BYTES:
        raise _invalid("memory_bytes", "exceeds the wasm32 address space", limit=True)
    return memory_bytes


@dataclass(frozen=True)
class MemorySpan:
    """One aligned f64[] span expressed as a wasm32 byte pointer and element count."""
    pointer: int
    length: int

    @property
    def byte_length(self) -> int:
        return self.length * _F64_BYTES

    @property
    def end(self) -> int:
        return self.pointer + self.byte_length


@dataclass(frozen=True)
class NamedMemorySpan:
    name: str
    span: MemorySpan


@dataclass(frozen=True)
class LinearMemoryPlan:
    """Deterministic, non-overlapping plan for host-owned input/output array buffers."""
    memory_bytes: int
    inputs: tuple[NamedMemorySpan, ...]
    outputs: tuple[NamedMemorySpan, ...]

    def input_span(self, name: str) -> MemorySpan:
        for item in self.inputs:
            if item.name == name:
                return item.span
        raise KeyError(name)

    def output_span(self, name: str) -> MemorySpan:
        for item in self.outputs:
            if item.name == name:
                return item.span
        raise KeyError(name)


def validate_f64_span(
    pointer: int,
    length: int,
    memory_bytes: int,
    *,
    max_array_length: int = DEFAULT_MAX_ARRAY_LENGTH,
) -> MemorySpan:
    """Validate one aligned pointer/length pair before reading or writing memory."""
    if type(memory_bytes) is not int or not WASM_PAGE_BYTES <= memory_bytes <= MAX_LINEAR_MEMORY_BYTES:
        raise _invalid("memory_bytes", f"must be between one page and {MAX_LINEAR_MEMORY_BYTES}", limit=True)
    if memory_bytes % WASM_PAGE_BYTES:
        raise _invalid("memory_bytes", "must be a multiple of the 64-KiB WASM page size")
    if type(max_array_length) is not int or not 1 <= max_array_length <= DEFAULT_MAX_ARRAY_LENGTH:
        raise _invalid("max_array_length", f"must be between 1 and {DEFAULT_MAX_ARRAY_LENGTH}")
    if type(pointer) is not int or not 0 <= pointer < WASM32_ADDRESS_BYTES:
        raise _invalid("pointer", "must be a wasm32 unsigned byte offset")
    if pointer < _NULL_GUARD_BYTES:
        raise _invalid("pointer", f"must be at or above the reserved {_NULL_GUARD_BYTES}-byte null guard")
    if pointer % _F64_BYTES:
        raise _invalid("pointer", "must be aligned to 8 bytes")
    if type(length) is not int or not 0 <= length <= max_array_length:
        raise _invalid("length", f"must be an integer between 0 and {max_array_length}", limit=True)
    byte_length = length * _F64_BYTES
    end = pointer + byte_length
    if end > WASM32_ADDRESS_BYTES:
        raise _invalid("span", "pointer plus byte length overflows wasm32 address space", limit=True)
    if end > memory_bytes:
        raise _invalid("span", f"range [{pointer}, {end}) exceeds linear memory size {memory_bytes}", limit=True)
    return MemorySpan(pointer, length)


def plan_linear_memory(
    input_lengths: Mapping[str, int],
    output_capacities: Mapping[str, int],
    *,
    max_array_length: int = DEFAULT_MAX_ARRAY_LENGTH,
    max_memory_bytes: int = MAX_LINEAR_MEMORY_BYTES,
) -> LinearMemoryPlan:
    """Plan 8-byte-aligned, non-overlapping spans in deterministic name order.

    The host owns allocation and lifetime. The first 16 bytes are reserved so a
    null/near-null pointer cannot be mistaken for a valid array. Output capacities
    are explicit and never inferred from untrusted WASM return metadata.
    """
    if not isinstance(input_lengths, Mapping) or not isinstance(output_capacities, Mapping):
        raise _invalid("memory_plan", "input_lengths and output_capacities must be mappings")
    if type(max_array_length) is not int or not 1 <= max_array_length <= DEFAULT_MAX_ARRAY_LENGTH:
        raise _invalid("max_array_length", f"must be between 1 and {DEFAULT_MAX_ARRAY_LENGTH}")
    if type(max_memory_bytes) is not int or not WASM_PAGE_BYTES <= max_memory_bytes <= MAX_LINEAR_MEMORY_BYTES:
        raise _invalid("max_memory_bytes", f"must be between one page and {MAX_LINEAR_MEMORY_BYTES}", limit=True)
    if max_memory_bytes % WASM_PAGE_BYTES:
        raise _invalid("max_memory_bytes", "must be a multiple of the 64-KiB WASM page size")

    cursor = _NULL_GUARD_BYTES

    def allocate(entries: Mapping[str, int], label: str) -> tuple[NamedMemorySpan, ...]:
        nonlocal cursor
        planned: list[NamedMemorySpan] = []
        names = list(entries.keys())
        if any(not isinstance(name, str) or not name for name in names):
            raise _invalid(label, "buffer names must be non-empty strings")
        for name in sorted(names):
            count = entries[name]
            if type(count) is not int or not 0 <= count <= max_array_length:
                raise _invalid(f"{label}.{name}", f"capacity must be between 0 and {max_array_length}", limit=True)
            cursor = (cursor + (_F64_BYTES - 1)) & ~(_F64_BYTES - 1)
            span = MemorySpan(cursor, count)
            cursor = span.end
            if cursor > max_memory_bytes or cursor > WASM32_ADDRESS_BYTES:
                raise _invalid("memory_plan", f"buffers exceed the {max_memory_bytes}-byte linear-memory budget", limit=True)
            planned.append(NamedMemorySpan(name, span))
        return tuple(planned)

    input_spans = allocate(input_lengths, "inputs")
    output_spans = allocate(output_capacities, "outputs")
    needed = max(WASM_PAGE_BYTES, (cursor + WASM_PAGE_BYTES - 1) // WASM_PAGE_BYTES * WASM_PAGE_BYTES)
    validate_memory_size(needed, max_memory_bytes=max_memory_bytes)
    return LinearMemoryPlan(needed, input_spans, output_spans)


def pack_f64_array(values: Sequence[object], *, max_array_length: int = DEFAULT_MAX_ARRAY_LENGTH) -> bytes:
    """Encode a finite f64[] as explicit little-endian IEEE-754 binary64 bytes."""
    if type(values) not in (list, tuple):
        raise _invalid("f64[]", "must be a built-in list or tuple")
    if type(max_array_length) is not int or not 1 <= max_array_length <= DEFAULT_MAX_ARRAY_LENGTH:
        raise _invalid("max_array_length", f"must be between 1 and {DEFAULT_MAX_ARRAY_LENGTH}")
    if len(values) > max_array_length:
        raise _invalid("f64[]", f"length {len(values)} exceeds limit {max_array_length}", limit=True)
    payload = bytearray(len(values) * _F64_BYTES)
    for index, value in enumerate(values):
        if type(value) not in (int, float):
            raise _invalid(f"f64[{index}]", f"expected int or float, got {type(value).__name__}")
        try:
            number = float(value)
        except (OverflowError, ValueError):
            raise _invalid(f"f64[{index}]", "cannot be represented as finite binary64") from None
        if not math.isfinite(number):
            raise _invalid(f"f64[{index}]", "must be finite")
        try:
            struct.pack_into("<d", payload, index * _F64_BYTES, number)
        except (OverflowError, struct.error):
            raise _invalid(f"f64[{index}]", "cannot be encoded as binary64") from None
    return bytes(payload)


def unpack_f64_array(payload: bytes | bytearray | memoryview, *, max_array_length: int = DEFAULT_MAX_ARRAY_LENGTH) -> tuple[float, ...]:
    """Decode an exact-length little-endian f64[] payload, rejecting non-finite values."""
    if type(payload) not in (bytes, bytearray) and not isinstance(payload, memoryview):
        raise _invalid("f64[] payload", "must be bytes-like")
    if isinstance(payload, memoryview) and (payload.itemsize != 1 or payload.format not in ("B", "b", "c")):
        raise _invalid("f64[] payload", "memoryview must expose raw bytes, not host-endian numeric elements")
    if type(max_array_length) is not int or not 1 <= max_array_length <= DEFAULT_MAX_ARRAY_LENGTH:
        raise _invalid("max_array_length", f"must be between 1 and {DEFAULT_MAX_ARRAY_LENGTH}")
    byte_count = payload.nbytes if isinstance(payload, memoryview) else len(payload)
    if byte_count % _F64_BYTES:
        raise _invalid("f64[] payload", "byte length must be a multiple of 8")
    count = byte_count // _F64_BYTES
    if count > max_array_length:
        raise _invalid("f64[] payload", f"element count {count} exceeds limit {max_array_length}", limit=True)
    raw = bytes(payload)
    result = tuple(struct.unpack_from("<d", raw, offset)[0] for offset in range(0, byte_count, _F64_BYTES))
    for index, value in enumerate(result):
        if not math.isfinite(value):
            raise _invalid(f"f64[{index}]", "decoded value must be finite")
    return result
