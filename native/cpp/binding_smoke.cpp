#include "nova_ffi.hpp"
#include <cassert>
#include <cstdint>
#include <iostream>

int main() {
    using nova::ffi::NovaStatus;
    assert(nova::ffi::abi_version() == ((0u << 16) | 1u));

    auto add = nova::ffi::i32_add_checked(20, 22);
    assert(add.ok());
    assert(add.value == 42);

    auto ov = nova::ffi::i32_add_checked(INT32_MAX, 1);
    assert(!ov.ok());
    assert(ov.status == NovaStatus::Overflow);

    auto div0 = nova::ffi::i32_div_checked(1, 0);
    assert(div0.status == NovaStatus::DivideByZero);

    auto uok = nova::ffi::u64_add_checked(UINT64_MAX - 1u, 1u);
    assert(uok.ok());
    assert(uok.value == UINT64_MAX);

    auto under = nova::ffi::u64_sub_checked(0u, 1u);
    assert(under.status == NovaStatus::Underflow);

    assert(nova::ffi::i32_add_null_out_status(1, 2) == NovaStatus::InvalidArgument);

    // ownership: move-only OutSlot
    nova::ffi::OutSlot<std::int32_t> slot;
    *slot.ptr() = 7;
    nova::ffi::OutSlot<std::int32_t> moved(std::move(slot));
    assert(moved.value() == 7);
    // moved-from slot is in valid reset state
    assert(slot.value() == 0);

    std::cout << "{\"ok\":true,\"abi_version\":" << nova::ffi::abi_version() << "}\n";
    return 0;
}
