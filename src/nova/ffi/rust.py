"""Rust FFI binding contract for the NOVA C ABI (U6-2).

The real safe Rust binding lives in `native/rust/` and maps C ABI status codes
to `Result<_, NovaError>` (panic-forbidden). Ownership is explicit: values are
copied by value; caller-owned output storage is modeled by `OutSlot<T>`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RustBinding:
    symbol: str
    signature: str
    ownership: str  # borrowed|owned|ffi-owned
    error_mode: str  # panic-forbidden|result

    def validate(self) -> None:
        if not self.symbol or not self.signature:
            raise ValueError('symbol/signature required')
        if self.ownership not in ('borrowed', 'owned', 'ffi-owned'):
            raise ValueError('invalid ownership')
        if self.error_mode not in ('panic-forbidden', 'result'):
            raise ValueError('invalid error_mode')


# Actual NOVA C ABI bindings exposed by native/rust.
NOVA_ABI_RUST_BINDINGS = (
    RustBinding('nova_abi_version', 'fn nova_abi_version() -> u32', 'borrowed', 'result'),
    RustBinding('nova_i32_add_checked', 'fn i32_add_checked(i32,i32) -> Result<i32,NovaError>', 'borrowed', 'result'),
    RustBinding('nova_i32_div_checked', 'fn i32_div_checked(i32,i32) -> Result<i32,NovaError>', 'borrowed', 'result'),
    RustBinding('nova_u64_add_checked', 'fn u64_add_checked(u64,u64) -> Result<u64,NovaError>', 'borrowed', 'result'),
    RustBinding('nova_u64_sub_checked', 'fn u64_sub_checked(u64,u64) -> Result<u64,NovaError>', 'borrowed', 'result'),
)


def validated_abi_bindings() -> tuple[RustBinding, ...]:
    for binding in NOVA_ABI_RUST_BINDINGS:
        binding.validate()
    return NOVA_ABI_RUST_BINDINGS
