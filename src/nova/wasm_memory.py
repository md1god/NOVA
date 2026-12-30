"""Bounded wasm32 linear-memory planning and f64[] wire-format primitives.

The host-side safety boundary is consumed by the experimental WASM array ABI in
src/nova/wasm.py. The currently supported execution slice is one f64[] input and
one row-major core.f64m.transpose output; other array/matrix operations remain
unsupported until their lowering and differential tests are implemented.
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
MAX_MEMORY_BUFFER_COUNT = 1_024
MAX_BUFFER_NAME_BYTES = 128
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

    def __post_init__(self) -> None:
        if type(self.pointer) is not int or not _NULL_GUARD_BYTES <= self.pointer < WASM32_ADDRESS_BYTES:
            raise _invalid("memory_span.pointer", "must be an integer wasm32 byte offset above the null guard")
        if self.pointer % _F64_BYTES:
            raise _invalid("memory_span.pointer", "must be aligned to 8 bytes")
        if type(self.length) is not int or not 0 <= self.length <= DEFAULT_MAX_ARRAY_LENGTH:
            raise _invalid("memory_span.length", f"must be an integer between 0 and {DEFAULT_MAX_ARRAY_LENGTH}", limit=True)
        if self.pointer + self.length * _F64_BYTES > WASM32_ADDRESS_BYTES:
            raise _invalid("memory_span", "pointer plus byte length overflows wasm32 address space", limit=True)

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

    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name:
            raise _invalid("memory_span.name", "must be a non-empty plain string")
        try:
            name_bytes = len(self.name.encode("utf-8"))
        except UnicodeEncodeError:
            raise _invalid("memory_span.name", "must contain valid Unicode scalar values") from None
        if name_bytes > MAX_BUFFER_NAME_BYTES:
            raise _invalid("memory_span.name", f"must be at most {MAX_BUFFER_NAME_BYTES} UTF-8 bytes", limit=True)
        if type(self.span) is not MemorySpan:
            raise _invalid("memory_span.span", "must be a validated MemorySpan")


@dataclass(frozen=True)
class LinearMemoryPlan:
    """Deterministic, non-overlapping plan for host-owned input/output array buffers."""
    memory_bytes: int
    inputs: tuple[NamedMemorySpan, ...]
    outputs: tuple[NamedMemorySpan, ...]

    def __post_init__(self) -> None:
        validate_memory_size(self.memory_bytes)
        if type(self.inputs) is not tuple or type(self.outputs) is not tuple:
            raise _invalid("memory_plan", "inputs and outputs must be immutable tuples")
        if len(self.inputs) + len(self.outputs) > MAX_MEMORY_BUFFER_COUNT:
            raise _invalid("memory_plan", f"buffer count exceeds {MAX_MEMORY_BUFFER_COUNT}", limit=True)
        for label, entries in (("inputs", self.inputs), ("outputs", self.outputs)):
            if any(type(item) is not NamedMemorySpan for item in entries):
                raise _invalid(label, "every entry must be a NamedMemorySpan")
            names = [item.name for item in entries]
            if len(names) != len(set(names)):
                raise _invalid(label, "buffer names must be unique within each group")
        spans = [item.span for item in self.inputs + self.outputs]
        if any(span.end > self.memory_bytes for span in spans):
            raise _invalid("memory_plan", "a planned span exceeds the declared linear-memory size", limit=True)
        ordered = sorted(spans, key=lambda span: (span.pointer, span.end))
        for left, right in zip(ordered, ordered[1:]):
            if left.end > right.pointer:
                raise _invalid("memory_plan", "planned memory spans must not overlap")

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
    if type(input_lengths) is not dict or type(output_capacities) is not dict:
        raise _invalid("memory_plan", "input_lengths and output_capacities must be built-in dictionaries")
    if type(max_array_length) is not int or not 1 <= max_array_length <= DEFAULT_MAX_ARRAY_LENGTH:
        raise _invalid("max_array_length", f"must be between 1 and {DEFAULT_MAX_ARRAY_LENGTH}")
    if len(input_lengths) + len(output_capacities) > MAX_MEMORY_BUFFER_COUNT:
        raise _invalid("memory_plan", f"buffer count exceeds {MAX_MEMORY_BUFFER_COUNT}", limit=True)
    if type(max_memory_bytes) is not int or not WASM_PAGE_BYTES <= max_memory_bytes <= MAX_LINEAR_MEMORY_BYTES:
        raise _invalid("max_memory_bytes", f"must be between one page and {MAX_LINEAR_MEMORY_BYTES}", limit=True)
    if max_memory_bytes % WASM_PAGE_BYTES:
        raise _invalid("max_memory_bytes", "must be a multiple of the 64-KiB WASM page size")

    cursor = _NULL_GUARD_BYTES

    def allocate(entries: Mapping[str, int], label: str) -> tuple[NamedMemorySpan, ...]:
        nonlocal cursor
        planned: list[NamedMemorySpan] = []
        names = list(entries.keys())
        if any(type(name) is not str or not name for name in names):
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
        if type(value) is int and not -(1 << 53) <= value <= (1 << 53):
            raise _invalid(
                f"f64[{index}]",
                "integer is outside the exactly representable binary64 input range [-2^53, 2^53]",
            )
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
