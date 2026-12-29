"""Memory-safety contract model for NOVA (U3-2).

This module is an executable specification model: it names the lifetime states,
allocation/layout classes, aliasing modes, atomic orderings, and unsafe
boundaries required by D-U3-1. It validates small contract descriptions and
borrow/transition rules.

It is NOT a runtime allocator, borrow checker, garbage collector, or backend.
Host-language memory management (Python/JS) remains an implementation detail and
must not leak into NOVA semantics. Where a rule requires compiler/runtime work
that does not exist yet, the rule is stated as a contract and tested here as a
model, not claimed as enforced by the interpreter.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class ValueCategory(str, Enum):
    """Object/value categories named by the U3-2 contract."""

    SCALAR_COPY = "scalar_copy"          # bool/i32/i64/u64/f64/bytes-fixed-small: copied, no alias
    OWNED_VALUE = "owned_value"          # single-owner aggregate/value (array/record/string/bytes)
    BORROWED_IMMUTABLE = "borrowed_immutable"  # read-only borrow, no mutation through this handle
    BORROWED_MUTABLE = "borrowed_mutable"      # unique mutable borrow
    REGION_HANDLE = "region_handle"      # explicit scoped arena/region lifetime
    SHARED_RC = "shared_rc"              # explicit opt-in acyclic shared counted handle
    RESOURCE_HANDLE = "resource_handle"  # capability-gated external resource (file/device/net/service)


class LifetimeState(str, Enum):
    """Observable lifetime state for an owned value/resource."""

    LIVE = "live"
    BORROWED_IMMUTABLE = "borrowed_immutable"
    BORROWED_MUTABLE = "borrowed_mutable"
    MOVED = "moved"
    DROPPED = "dropped"


class AllocationKind(str, Enum):
    """Allocation/lifetime strategy. Allocation is explicit in semantics."""

    VALUE = "value"            # inline/scalar/SSA value, no heap identity
    REGION_ARENA = "region_arena"  # scoped arena; bulk deterministic release at region drop
    SHARED_RC = "shared_rc"    # explicit counted shared ownership, acyclic only
    HOST_RESOURCE = "host_resource"  # external resource owned by a capability handle


class AliasingMode(str, Enum):
    """Aliasing classification."""

    NO_ALIAS = "no_alias"          # disjoint/copy/unique
    IMMUTABLE_SHARED = "immutable_shared"  # many readers, no writers
    MUTABLE_UNIQUE = "mutable_unique"      # exactly one writer, no other readers/writers
    UNSAFE_RAW = "unsafe_raw"      # raw/foreign aliasing; only inside unsafe boundary


class AtomicOrdering(str, Enum):
    """Memory ordering for atomic operations (contract subset)."""

    RELAXED = "relaxed"
    ACQUIRE = "acquire"
    RELEASE = "release"
    ACQ_REL = "acq_rel"
    SEQ_CST = "seq_cst"


LOAD_ORDERINGS = {
    AtomicOrdering.RELAXED,
    AtomicOrdering.ACQUIRE,
    AtomicOrdering.SEQ_CST,
}
STORE_ORDERINGS = {
    AtomicOrdering.RELAXED,
    AtomicOrdering.RELEASE,
    AtomicOrdering.SEQ_CST,
}
RMW_ORDERINGS = set(AtomicOrdering)


class UnsafeBoundary(str, Enum):
    """Operations that cross NOVA's safe memory/effect contract."""

    FOREIGN_CALL = "foreign_call"
    RAW_POINTER = "raw_pointer"
    RAW_BYTES_VIEW = "raw_bytes_view"
    MANUAL_ALLOC_RELEASE = "manual_alloc_release"
    UNSYNCHRONIZED_SHARED_MUTATION = "unsynchronized_shared_mutation"
    TRANSMUTE_LAYOUT = "transmute_layout"


@dataclass(frozen=True)
class Layout:
    """Static layout descriptor (bytes). This is a contract model, not ABI proof."""

    name: str
    size_bytes: int
    align_bytes: int
    mutable: bool = False

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("layout name must be non-empty")
        if self.size_bytes < 0:
            raise ValueError("size_bytes must be >= 0")
        if self.align_bytes <= 0 or (self.align_bytes & (self.align_bytes - 1)) != 0:
            raise ValueError("align_bytes must be a positive power of two")
        if self.size_bytes % self.align_bytes != 0:
            # Scalars/handles are naturally aligned; aggregates may pad in real ABI.
            # The model requires explicit, aligned sizes to avoid silent layout bugs.
            raise ValueError("size_bytes must be a multiple of align_bytes")


# Contract-level scalar/handle layouts. Aggregate layout is explicit per type.
SCALAR_LAYOUTS: dict[str, Layout] = {
    "bool": Layout("bool", 1, 1, False),
    "i32": Layout("i32", 4, 4, False),
    "u32": Layout("u32", 4, 4, False),
    "i64": Layout("i64", 8, 8, False),
    "u64": Layout("u64", 8, 8, False),
    "f64": Layout("f64", 8, 8, False),
    "resource_handle": Layout("resource_handle", 8, 8, False),
    "region_handle": Layout("region_handle", 8, 8, False),
    "rc_handle": Layout("rc_handle", 8, 8, False),
}


class MemoryContractError(ValueError):
    """Raised when a memory-safety contract rule is violated in the model."""


def _fail(message: str) -> None:
    raise MemoryContractError(message)


def validate_layout(layout: Layout) -> None:
    """Validate a layout descriptor (constructor already enforces invariants)."""
    Layout(layout.name, layout.size_bytes, layout.align_bytes, layout.mutable)


def layout_for_scalar(name: str) -> Layout:
    try:
        return SCALAR_LAYOUTS[name]
    except KeyError as exc:
        raise MemoryContractError(f"unknown scalar layout: {name}") from exc


def can_read(state: LifetimeState) -> bool:
    return state in {LifetimeState.LIVE, LifetimeState.BORROWED_IMMUTABLE, LifetimeState.BORROWED_MUTABLE}


def can_write(state: LifetimeState) -> bool:
    # Only the unique owner/mutable context may write. A mutable borrow state means
    # the owner is locked but the active mutable borrow may write through controlled API.
    return state in {LifetimeState.LIVE, LifetimeState.BORROWED_MUTABLE}


def can_move(state: LifetimeState) -> bool:
    return state == LifetimeState.LIVE


def can_drop(state: LifetimeState) -> bool:
    # Dropping an already-dropped/moved value is a contract error (double-free/use-after-move).
    return state == LifetimeState.LIVE


def check_read(state: LifetimeState, *, via: str = "owner") -> None:
    if not can_read(state):
        _fail(f"cannot read {via} value in state {state.value}")


def check_write(state: LifetimeState, *, via: str = "owner") -> None:
    if not can_write(state):
        _fail(f"cannot write {via} value in state {state.value}")


def check_move(state: LifetimeState) -> None:
    if state == LifetimeState.MOVED:
        _fail("cannot move value: already moved (use-after-move)")
    if state == LifetimeState.DROPPED:
        _fail("cannot move value: already dropped (use-after-drop)")
    if state in {LifetimeState.BORROWED_IMMUTABLE, LifetimeState.BORROWED_MUTABLE}:
        _fail(f"cannot move value while borrowed ({state.value})")


def check_drop(state: LifetimeState) -> None:
    if state == LifetimeState.DROPPED:
        _fail("double drop: value already dropped")
    if state == LifetimeState.MOVED:
        _fail("cannot drop moved value (owner no longer owns it)")
    if state in {LifetimeState.BORROWED_IMMUTABLE, LifetimeState.BORROWED_MUTABLE}:
        _fail(f"cannot drop value while borrowed ({state.value})")


@dataclass(frozen=True)
class BorrowState:
    """Abstract borrow bookkeeping for one owned value."""

    immutable_borrows: int = 0
    mutable_borrows: int = 0

    def __post_init__(self) -> None:
        if type(self.immutable_borrows) is not int or type(self.mutable_borrows) is not int:
            raise ValueError("borrow counts must be plain integers, not bool or float")
        if self.immutable_borrows < 0 or self.mutable_borrows < 0:
            raise ValueError("borrow counts must be >= 0")
        if self.mutable_borrows > 1:
            raise ValueError("at most one mutable borrow is allowed")
        if self.mutable_borrows and self.immutable_borrows:
            raise ValueError("mutable borrow cannot coexist with immutable borrows")


def _validate_borrow_state(state: LifetimeState, borrows: BorrowState) -> None:
    """Reject impossible state/count pairs before applying a lifetime transition.

    The state enum and borrow counters are two views of the same contract. They
    must agree; otherwise an end-borrow operation could accidentally turn a
    moved/dropped value back into LIVE.
    """
    if not isinstance(state, LifetimeState):
        _fail("unknown lifetime state")
    if not isinstance(borrows, BorrowState):
        _fail("borrow transitions require a BorrowState")
    immutable = borrows.immutable_borrows
    mutable = borrows.mutable_borrows
    valid = (
        (state == LifetimeState.LIVE and immutable == 0 and mutable == 0)
        or (state == LifetimeState.BORROWED_IMMUTABLE and immutable > 0 and mutable == 0)
        or (state == LifetimeState.BORROWED_MUTABLE and immutable == 0 and mutable == 1)
        or (state in {LifetimeState.MOVED, LifetimeState.DROPPED} and immutable == 0 and mutable == 0)
    )
    if not valid:
        _fail(
            f"lifetime state {state.value} is inconsistent with borrow counts "
            f"(immutable={immutable}, mutable={mutable})"
        )


def begin_immutable_borrow(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    if state in {LifetimeState.MOVED, LifetimeState.DROPPED}:
        _fail(f"cannot borrow value in state {state.value}")
    if borrows.mutable_borrows:
        _fail("cannot create immutable borrow while mutable borrow is active")
    return (
        LifetimeState.BORROWED_IMMUTABLE,
        BorrowState(borrows.immutable_borrows + 1, 0),
    )


def begin_mutable_borrow(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    if state in {LifetimeState.MOVED, LifetimeState.DROPPED}:
        _fail(f"cannot borrow value in state {state.value}")
    if borrows.mutable_borrows or borrows.immutable_borrows:
        _fail("cannot create mutable borrow while any borrow is active")
    return (LifetimeState.BORROWED_MUTABLE, BorrowState(0, 1))


def end_immutable_borrow(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    if borrows.immutable_borrows <= 0 or borrows.mutable_borrows != 0:
        _fail("no immutable borrow to end")
    remaining = borrows.immutable_borrows - 1
    next_state = LifetimeState.BORROWED_IMMUTABLE if remaining else LifetimeState.LIVE
    return (next_state, BorrowState(remaining, 0))


def end_mutable_borrow(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    if borrows.mutable_borrows != 1 or borrows.immutable_borrows != 0:
        _fail("no mutable borrow to end")
    return (LifetimeState.LIVE, BorrowState(0, 0))


def move_value(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    check_move(state)
    if borrows.immutable_borrows or borrows.mutable_borrows:
        _fail("cannot move value while borrows are tracked")
    return (LifetimeState.MOVED, BorrowState(0, 0))


def drop_value(state: LifetimeState, borrows: BorrowState) -> tuple[LifetimeState, BorrowState]:
    _validate_borrow_state(state, borrows)
    check_drop(state)
    if borrows.immutable_borrows or borrows.mutable_borrows:
        _fail("cannot drop value while borrows are tracked")
    return (LifetimeState.DROPPED, BorrowState(0, 0))

def check_atomic_ordering(op: str, ordering: AtomicOrdering) -> None:
    """Validate memory ordering for an atomic operation class.

    op is one of: load, store, rmw (read-modify-write/cmpxchg).
    """
    if op == "load":
        allowed = LOAD_ORDERINGS
    elif op == "store":
        allowed = STORE_ORDERINGS
    elif op == "rmw":
        allowed = RMW_ORDERINGS
    else:
        _fail(f"unknown atomic operation class: {op}")
    if ordering not in allowed:
        _fail(f"atomic {op} cannot use ordering {ordering.value}")


def validate_atomic_access(
    *,
    shared: bool,
    ordering: AtomicOrdering,
    op: str,
    target_is_atomic: bool,
) -> None:
    """Contract rule for atomics: shared mutable access must be atomic and ordered."""
    if shared and not target_is_atomic:
        _fail("shared mutable access requires an atomic target (data race forbidden)")
    if not target_is_atomic:
        _fail("atomic operation requires an atomic target")
    check_atomic_ordering(op, ordering)


def validate_allocation(
    kind: AllocationKind,
    *,
    capability_gated: bool,
    deterministic_release: bool,
    region_scoped: bool = False,
    acyclic_proof: bool | None = None,
) -> None:
    """Validate allocation contract properties."""
    if not deterministic_release:
        _fail("allocation must have deterministic release/cleanup rule")
    if kind == AllocationKind.VALUE:
        # value/stack/SSA: no heap identity, no capability.
        return
    if kind == AllocationKind.REGION_ARENA:
        if not region_scoped:
            _fail("region allocation must be region-scoped")
        return
    if kind == AllocationKind.SHARED_RC:
        if acyclic_proof is not True:
            _fail("shared RC allocation requires explicit acyclic proof/guarantee")
        return
    if kind == AllocationKind.HOST_RESOURCE:
        if not capability_gated:
            _fail("host resource allocation requires capability gating")
        return
    _fail(f"unknown allocation kind: {kind}")


UNSAFE_PREFLIGHT: dict[UnsafeBoundary, tuple[str, ...]] = {
    UnsafeBoundary.FOREIGN_CALL: (
        "declared_ffi_signature",
        "capability_checked",
        "input_layout_validated",
        "error_mapping_defined",
    ),
    UnsafeBoundary.RAW_POINTER: (
        "pointer_non_null_or_option_checked",
        "target_live",
        "bounds_known",
        "alignment_verified",
        "aliasing_rule_satisfied",
    ),
    UnsafeBoundary.RAW_BYTES_VIEW: (
        "target_live",
        "bounds_known",
        "alignment_verified",
        "no_mutable_alias",
    ),
    UnsafeBoundary.MANUAL_ALLOC_RELEASE: (
        "allocator_identity_known",
        "size_and_align_valid",
        "ownership_transferred_or_released_once",
        "release_on_error_path",
    ),
    UnsafeBoundary.UNSYNCHRONIZED_SHARED_MUTATION: (
        "single_thread_proof_or_atomic_contract",
        "no_data_race",
    ),
    UnsafeBoundary.TRANSMUTE_LAYOUT: (
        "source_layout_known",
        "target_layout_known",
        "bit_pattern_valid",
        "no_padding_leak",
    ),
}


def validate_unsafe_boundary(
    boundary: UnsafeBoundary,
    *,
    preconditions: Mapping[str, bool],
    audited: bool,
) -> None:
    """Validate that an unsafe boundary is explicitly guarded.

    This is a contract check, not a proof. It fails closed when required
    preconditions are missing or false.
    """
    if not audited:
        _fail(f"unsafe boundary {boundary.value} requires explicit audit/unsafe block")
    required = UNSAFE_PREFLIGHT[boundary]
    missing = [name for name in required if not preconditions.get(name, False)]
    if missing:
        _fail(
            f"unsafe boundary {boundary.value} missing preconditions: "
            + ", ".join(missing)
        )


def contract_summary() -> dict[str, Any]:
    """Stable summary used by tests/docs to anchor the U3-2 contract."""
    return {
        "decision": "D-U3-1",
        "lifetime_states": [s.value for s in LifetimeState],
        "value_categories": [c.value for c in ValueCategory],
        "allocation_kinds": [k.value for k in AllocationKind],
        "aliasing_modes": [m.value for m in AliasingMode],
        "atomic_orderings": [o.value for o in AtomicOrdering],
        "unsafe_boundaries": [b.value for b in UnsafeBoundary],
        "load_orderings": sorted(o.value for o in LOAD_ORDERINGS),
        "store_orderings": sorted(o.value for o in STORE_ORDERINGS),
        "rmw_orderings": sorted(o.value for o in RMW_ORDERINGS),
        "unsafe_preflight": {
            k.value: list(v) for k, v in UNSAFE_PREFLIGHT.items()
        },
        "scalar_layouts": {
            name: {
                "size_bytes": layout.size_bytes,
                "align_bytes": layout.align_bytes,
                "mutable": layout.mutable,
            }
            for name, layout in SCALAR_LAYOUTS.items()
        },
    }
