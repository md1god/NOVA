# NOVA C ABI 0.1 — scalar interoperability slice

**Status:** Partial implementation. A versioned C header, C11 implementation and Python ctypes loader cover checked i32 and u64 arithmetic on Linux. This is not yet a stable, complete ABI for Core Graphs or all NOVA value types.

## 1. ABI surface

Public header: native/c/nova_abi.h. Implementation: native/c/nova_abi.c. Python wrapper: src/nova/ffi/c_abi.py.

The ABI version is encoded as (major << 16) | minor; this slice is 0.1. Public inputs and outputs use fixed-width uint32_t, int32_t and uint64_t. Functions return a uint32_t status and write results through a caller-owned output pointer.

| Function | Semantics |
|---|---|
| nova_abi_version | Returns the encoded ABI version. |
| nova_i32_add_checked | Checked signed 32-bit addition. |
| nova_i32_div_checked | Division truncated toward zero; zero divisor and INT32_MIN / -1 fail. |
| nova_u64_add_checked | Checked unsigned 64-bit addition. |
| nova_u64_sub_checked | Checked unsigned 64-bit subtraction. |

## 2. Status values

| Value | Name | Meaning |
|---:|---|---|
| 0 | NOVA_STATUS_OK | Output is valid. |
| 1 | NOVA_STATUS_INVALID_ARGUMENT | Required output pointer is null. |
| 2 | NOVA_STATUS_OVERFLOW | Result is outside the destination integer range. |
| 3 | NOVA_STATUS_DIVIDE_BY_ZERO | Division denominator is zero. |
| 4 | NOVA_STATUS_UNDERFLOW | Unsigned subtraction would become negative. |

Every function validates the output pointer before writing. On non-zero status the output is unspecified and must be ignored. The library does not allocate memory, retain caller pointers, throw C++ exceptions, or cross the ABI with Python objects.

## 3. Ownership and calling rules

- The caller owns every pointer passed to the ABI and every output location.
- The callee does not retain pointers or return owned memory in this slice.
- No implicit string encoding, allocator, callback, thread, or exception convention is defined.
- Integers are passed in their declared fixed-width C types; wrappers must reject Python bools and out-of-range integers instead of relying on ctypes truncation.
- Loaders must call nova_abi_version before using other entry points and reject an incompatible major/minor version.

## 4. Verification

tests/test_ffi_c.py compiles native/c/nova_abi.c with a C11 compiler using warnings-as-errors, loads the shared library with ctypes and tests normal results, overflow, divide-by-zero, unsigned underflow, null output pointers and Python-side range checks.

CI evidence is pending. The current automated test is Linux-only; it does not establish Windows DLL export behavior, macOS dylib behavior, cross-compilation, stable symbol versioning, or a complete Core Graph ABI.

## 5. Not implemented

- Graph/module creation, validation, execution, receipts or proofs through the C ABI.
- Bytes/string/array/f64 structs, opaque handles, buffer ownership, callbacks or asynchronous lifetimes.
- Windows/macOS build automation, ABI compatibility tests across compilers/architectures, package distribution or version negotiation beyond 0.1.
- Security sandboxing. A C ABI call is native code and carries the caller process's authority.
