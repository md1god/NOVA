"""ctypes adapter for the NOVA C ABI v0.1 scalar slice.

The caller supplies an already-built shared library. This module does not build
native code, transfer ownership, or translate Python exceptions across C.
"""
from __future__ import annotations

import ctypes
import os
from typing import Any

ABI_MAJOR = 0
ABI_MINOR = 1
ABI_VERSION_ENCODED = (ABI_MAJOR << 16) | ABI_MINOR

STATUS_OK = 0
STATUS_INVALID_ARGUMENT = 1
STATUS_OVERFLOW = 2
STATUS_DIVIDE_BY_ZERO = 3
STATUS_UNDERFLOW = 4

I32_MIN = -(2**31)
I32_MAX = 2**31 - 1
U64_MAX = 2**64 - 1


class CAbiError(RuntimeError):
    """Stable Python-side wrapper error for a non-zero C ABI status."""

    def __init__(self, status: int, function: str) -> None:
        self.status = int(status)
        self.function = function
        super().__init__(f"{function} failed with NOVA C ABI status {status}.")


def _checked_int(value: Any, minimum: int, maximum: int, name: str) -> int:
    if type(value) is not int or value < minimum or value > maximum:
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}].")
    return value


class CAbiLibrary:
    """Load and call the supported scalar functions in a NOVA ABI v0.1 library."""

    def __init__(self, library_path: str | os.PathLike[str]) -> None:
        self.path = os.fspath(library_path)
        self._library = ctypes.CDLL(self.path)
        version_fn = self._library.nova_abi_version
        version_fn.argtypes = []
        version_fn.restype = ctypes.c_uint32
        actual_version = int(version_fn())
        if actual_version != ABI_VERSION_ENCODED:
            actual_major = actual_version >> 16
            actual_minor = actual_version & 0xFFFF
            raise RuntimeError(
                f"incompatible NOVA C ABI {actual_major}.{actual_minor}; "
                f"expected {ABI_MAJOR}.{ABI_MINOR}."
            )

        self._i32_add = self._library.nova_i32_add_checked
        self._i32_add.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.POINTER(ctypes.c_int32)]
        self._i32_add.restype = ctypes.c_uint32

        self._i32_div = self._library.nova_i32_div_checked
        self._i32_div.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.POINTER(ctypes.c_int32)]
        self._i32_div.restype = ctypes.c_uint32

        self._u64_add = self._library.nova_u64_add_checked
        self._u64_add.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64)]
        self._u64_add.restype = ctypes.c_uint32

        self._u64_sub = self._library.nova_u64_sub_checked
        self._u64_sub.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64)]
        self._u64_sub.restype = ctypes.c_uint32

    @staticmethod
    def _status(status: int, function: str) -> None:
        if status != STATUS_OK:
            raise CAbiError(status, function)

    def i32_add_checked(self, left: int, right: int) -> int:
        left = _checked_int(left, I32_MIN, I32_MAX, "left")
        right = _checked_int(right, I32_MIN, I32_MAX, "right")
        output = ctypes.c_int32()
        status = int(self._i32_add(left, right, ctypes.byref(output)))
        self._status(status, "nova_i32_add_checked")
        return int(output.value)

    def i32_div_checked(self, left: int, right: int) -> int:
        left = _checked_int(left, I32_MIN, I32_MAX, "left")
        right = _checked_int(right, I32_MIN, I32_MAX, "right")
        output = ctypes.c_int32()
        status = int(self._i32_div(left, right, ctypes.byref(output)))
        self._status(status, "nova_i32_div_checked")
        return int(output.value)

    def u64_add_checked(self, left: int, right: int) -> int:
        left = _checked_int(left, 0, U64_MAX, "left")
        right = _checked_int(right, 0, U64_MAX, "right")
        output = ctypes.c_uint64()
        status = int(self._u64_add(left, right, ctypes.byref(output)))
        self._status(status, "nova_u64_add_checked")
        return int(output.value)

    def u64_sub_checked(self, left: int, right: int) -> int:
        left = _checked_int(left, 0, U64_MAX, "left")
        right = _checked_int(right, 0, U64_MAX, "right")
        output = ctypes.c_uint64()
        status = int(self._u64_sub(left, right, ctypes.byref(output)))
        self._status(status, "nova_u64_sub_checked")
        return int(output.value)
