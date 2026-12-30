#define NOVA_ABI_BUILD
#include "nova_abi.h"

#include <limits.h>
#include <stddef.h>

uint32_t nova_abi_version(void) {
    return NOVA_ABI_VERSION_ENCODED;
}

uint32_t nova_i32_add_checked(int32_t left, int32_t right, int32_t *out_value) {
    int64_t result;
    if (out_value == NULL) {
        return NOVA_STATUS_INVALID_ARGUMENT;
    }
    result = (int64_t)left + (int64_t)right;
    if (result < INT32_MIN || result > INT32_MAX) {
        return NOVA_STATUS_OVERFLOW;
    }
    *out_value = (int32_t)result;
    return NOVA_STATUS_OK;
}

uint32_t nova_i32_div_checked(int32_t left, int32_t right, int32_t *out_value) {
    if (out_value == NULL) {
        return NOVA_STATUS_INVALID_ARGUMENT;
    }
    if (right == 0) {
        return NOVA_STATUS_DIVIDE_BY_ZERO;
    }
    if (left == INT32_MIN && right == -1) {
        return NOVA_STATUS_OVERFLOW;
    }
    *out_value = left / right;
    return NOVA_STATUS_OK;
}

uint32_t nova_u64_add_checked(uint64_t left, uint64_t right, uint64_t *out_value) {
    if (out_value == NULL) {
        return NOVA_STATUS_INVALID_ARGUMENT;
    }
    if (UINT64_MAX - left < right) {
        return NOVA_STATUS_OVERFLOW;
    }
    *out_value = left + right;
    return NOVA_STATUS_OK;
}

uint32_t nova_u64_sub_checked(uint64_t left, uint64_t right, uint64_t *out_value) {
    if (out_value == NULL) {
        return NOVA_STATUS_INVALID_ARGUMENT;
    }
    if (left < right) {
        return NOVA_STATUS_UNDERFLOW;
    }
    *out_value = left - right;
    return NOVA_STATUS_OK;
}
