#ifndef NOVA_ABI_H
#define NOVA_ABI_H

#include <stdint.h>

#if defined(_WIN32)
#  if defined(NOVA_ABI_BUILD)
#    define NOVA_ABI_API __declspec(dllexport)
#  else
#    define NOVA_ABI_API __declspec(dllimport)
#  endif
#else
#  define NOVA_ABI_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* NOVA C ABI v0.1. All public scalar widths and status values are explicit. */
#define NOVA_ABI_VERSION_MAJOR UINT32_C(0)
#define NOVA_ABI_VERSION_MINOR UINT32_C(1)
#define NOVA_ABI_VERSION_ENCODED ((NOVA_ABI_VERSION_MAJOR << 16) | NOVA_ABI_VERSION_MINOR)

#define NOVA_STATUS_OK UINT32_C(0)
#define NOVA_STATUS_INVALID_ARGUMENT UINT32_C(1)
#define NOVA_STATUS_OVERFLOW UINT32_C(2)
#define NOVA_STATUS_DIVIDE_BY_ZERO UINT32_C(3)
#define NOVA_STATUS_UNDERFLOW UINT32_C(4)

/*
 * Returns (major << 16) | minor. This function has no allocation or ownership
 * side effects and is safe to call before any other ABI function.
 */
NOVA_ABI_API uint32_t nova_abi_version(void);

/*
 * The caller owns out_value and must pass a writable, non-null pointer.
 * Functions never retain the pointer, allocate memory, or throw exceptions.
 */
NOVA_ABI_API uint32_t nova_i32_add_checked(int32_t left, int32_t right, int32_t *out_value);
NOVA_ABI_API uint32_t nova_i32_div_checked(int32_t left, int32_t right, int32_t *out_value);
NOVA_ABI_API uint32_t nova_u64_add_checked(uint64_t left, uint64_t right, uint64_t *out_value);
NOVA_ABI_API uint32_t nova_u64_sub_checked(uint64_t left, uint64_t right, uint64_t *out_value);

#ifdef __cplusplus
}
#endif

#endif /* NOVA_ABI_H */
