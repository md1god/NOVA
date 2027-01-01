"""C++ FFI binding contract for the NOVA C ABI (U6-2).

The real C++ binding lives in `native/cpp/nova_ffi.hpp` and returns
`StatusOr<T>` status codes (no-throw). Ownership is explicit: caller-owned
move-only `OutSlot<T>` models output storage; no heap ownership crosses FFI.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CppBinding:
    symbol: str
    signature: str
    ownership: str  # caller-owns|callee-owns|shared
    error_mode: str  # no-throw|status-code

    def validate(self) -> None:
        if not self.symbol or not self.signature:
            raise ValueError('symbol/signature required')
        if self.ownership not in ('caller-owns', 'callee-owns', 'shared'):
            raise ValueError('invalid ownership')
        if self.error_mode not in ('no-throw', 'status-code'):
            raise ValueError('invalid error_mode')


# Actual NOVA C ABI bindings exposed by native/cpp.
NOVA_ABI_CPP_BINDINGS = (
    CppBinding('nova_abi_version', 'uint32_t abi_version() noexcept', 'caller-owns', 'no-throw'),
    CppBinding('nova_i32_add_checked', 'StatusOr<int32_t> i32_add_checked(int32_t,int32_t) noexcept', 'caller-owns', 'status-code'),
    CppBinding('nova_i32_div_checked', 'StatusOr<int32_t> i32_div_checked(int32_t,int32_t) noexcept', 'caller-owns', 'status-code'),
    CppBinding('nova_u64_add_checked', 'StatusOr<uint64_t> u64_add_checked(uint64_t,uint64_t) noexcept', 'caller-owns', 'status-code'),
    CppBinding('nova_u64_sub_checked', 'StatusOr<uint64_t> u64_sub_checked(uint64_t,uint64_t) noexcept', 'caller-owns', 'status-code'),
)


def validated_abi_bindings() -> tuple[CppBinding, ...]:
    for binding in NOVA_ABI_CPP_BINDINGS:
        binding.validate()
    return NOVA_ABI_CPP_BINDINGS
