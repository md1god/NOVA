#ifndef NOVA_CPP_FFI_HPP
#define NOVA_CPP_FFI_HPP

// C++ bindings over the NOVA C ABI with explicit ownership and error contracts.
//
// Ownership contract:
// - No heap ownership crosses the ABI boundary. All values are copied by value.
// - OutSlot<T> is a caller-owned, move-only RAII object modeling exclusive
//   ownership of output storage passed to the ABI. It cannot be copied (prevents
//   double-ownership) and releases ownership on destruction.
// - The ABI never retains pointers to caller-owned slots.
//
// Error contract:
// - No exceptions are thrown (no-throw contract).
// - Every fallible operation returns NovaStatus / StatusOr<T> status codes.

#include <cstdint>
#include <utility>

extern "C" {
#include "../c/nova_abi.h"
}

namespace nova::ffi {

enum class NovaStatus : std::uint32_t {
    Ok = NOVA_STATUS_OK,
    InvalidArgument = NOVA_STATUS_INVALID_ARGUMENT,
    Overflow = NOVA_STATUS_OVERFLOW,
    DivideByZero = NOVA_STATUS_DIVIDE_BY_ZERO,
    Underflow = NOVA_STATUS_UNDERFLOW,
};

inline const char* status_name(NovaStatus s) noexcept {
    switch (s) {
        case NovaStatus::Ok: return "ok";
        case NovaStatus::InvalidArgument: return "invalid_argument";
        case NovaStatus::Overflow: return "overflow";
        case NovaStatus::DivideByZero: return "divide_by_zero";
        case NovaStatus::Underflow: return "underflow";
    }
    return "unknown";
}

// Caller-owned output slot. Move-only RAII ownership.
template <typename T>
class OutSlot {
public:
    OutSlot() noexcept : value_{} {}
    ~OutSlot() = default;
    OutSlot(const OutSlot&) = delete;
    OutSlot& operator=(const OutSlot&) = delete;
    OutSlot(OutSlot&& other) noexcept : value_(other.value_) { other.value_ = T{}; }
    OutSlot& operator=(OutSlot&& other) noexcept {
        if (this != &other) {
            value_ = other.value_;
            other.value_ = T{};
        }
        return *this;
    }

    T* ptr() noexcept { return &value_; }
    const T& value() const noexcept { return value_; }

private:
    T value_;
};

template <typename T>
struct StatusOr {
    NovaStatus status;
    T value;

    bool ok() const noexcept { return status == NovaStatus::Ok; }
};

inline std::uint32_t abi_version() noexcept {
    return ::nova_abi_version();
}

inline StatusOr<std::int32_t> i32_add_checked(std::int32_t left, std::int32_t right) noexcept {
    OutSlot<std::int32_t> out;
    NovaStatus st = static_cast<NovaStatus>(::nova_i32_add_checked(left, right, out.ptr()));
    return StatusOr<std::int32_t>{st, out.value()};
}

inline StatusOr<std::int32_t> i32_div_checked(std::int32_t left, std::int32_t right) noexcept {
    OutSlot<std::int32_t> out;
    NovaStatus st = static_cast<NovaStatus>(::nova_i32_div_checked(left, right, out.ptr()));
    return StatusOr<std::int32_t>{st, out.value()};
}

inline StatusOr<std::uint64_t> u64_add_checked(std::uint64_t left, std::uint64_t right) noexcept {
    OutSlot<std::uint64_t> out;
    NovaStatus st = static_cast<NovaStatus>(::nova_u64_add_checked(left, right, out.ptr()));
    return StatusOr<std::uint64_t>{st, out.value()};
}

inline StatusOr<std::uint64_t> u64_sub_checked(std::uint64_t left, std::uint64_t right) noexcept {
    OutSlot<std::uint64_t> out;
    NovaStatus st = static_cast<NovaStatus>(::nova_u64_sub_checked(left, right, out.ptr()));
    return StatusOr<std::uint64_t>{st, out.value()};
}

inline NovaStatus i32_add_null_out_status(std::int32_t left, std::int32_t right) noexcept {
    return static_cast<NovaStatus>(::nova_i32_add_checked(left, right, nullptr));
}

} // namespace nova::ffi

#endif
