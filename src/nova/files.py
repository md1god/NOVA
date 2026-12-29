"""Fail-closed host boundary for capability-gated file/audio reads.

This is a minimal S3-2 slice: File.Read only, bounded bytes, explicit host grants.
No ambient access, no path traversal, no symlink escapes, no network semantics.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError

FILE_READ_AUTHORITY = "File.Read"
AUDIO_READ_AUTHORITY = "Audio.Read"

# op -> (input names, input types, output type)
FILE_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "core.file.read.bytes": (("path", "max_bytes"), ("str", "i32"), "bytes"),
}


def _fail(message: str, *, code: str = ErrorCode.VALIDATION_ERROR,
          category: str = ErrorCategory.VALIDATION, payload: dict[str, Any] | None = None) -> None:
    raise NovaError(message, code=code, category=category, payload=payload)


def _scope_root(scope: Any, where: str) -> Path:
    if not isinstance(scope, str) or not scope:
        _fail(
            f"{where}: File.Read capability requires an explicit string scope root.",
            code=ErrorCode.CAPABILITY_MISSING,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "authority": FILE_READ_AUTHORITY},
        )
    root = Path(scope)
    if not root.is_absolute():
        _fail(
            f"{where}: File.Read scope root must be absolute.",
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "authority": FILE_READ_AUTHORITY},
        )
    try:
        if root.is_symlink():
            _fail(
                f"{where}: File.Read scope root must not be a symlink.",
                code=ErrorCode.CAPABILITY_AUTHORITY,
                category=ErrorCategory.CAPABILITY,
                payload={"where": where, "authority": FILE_READ_AUTHORITY},
            )
        resolved = root.resolve(strict=True)
    except NovaError:
        raise
    except OSError as exc:
        _fail(
            f"{where}: File.Read scope root is not accessible.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "authority": FILE_READ_AUTHORITY, "detail": type(exc).__name__},
        )
    if not resolved.is_dir():
        _fail(
            f"{where}: File.Read scope root must be a directory.",
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "authority": FILE_READ_AUTHORITY},
        )
    return resolved


def _resolve_scoped_path(root: Path, requested: str, where: str) -> Path:
    if not isinstance(requested, str) or not requested:
        _fail(f"{where}: file path must be a non-empty string.",
              code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION,
              payload={"where": where})
    if "\x00" in requested:
        _fail(f"{where}: file path contains NUL.", code=ErrorCode.INVALID_INPUT,
              category=ErrorCategory.VALIDATION, payload={"where": where})
    raw = Path(requested)
    if raw.is_absolute():
        _fail(f"{where}: absolute paths are not allowed; use a path relative to the granted scope.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
              payload={"where": where, "authority": FILE_READ_AUTHORITY})
    # Reject lexical traversal before touching filesystem.
    if any(part in ("..", "") for part in raw.parts):
        # empty part catches trailing slash oddities; '..' catches traversal
        _fail(f"{where}: path traversal is not allowed.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
              payload={"where": where, "authority": FILE_READ_AUTHORITY})
    candidate = root / raw
    # Reject symlinks anywhere in the path (including final component).
    root_parts = root.parts
    cur = root
    for part in raw.parts:
        cur = cur / part
        try:
            if cur.is_symlink():
                _fail(f"{where}: symlinks are not allowed in File.Read paths.",
                      code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
                      payload={"where": where, "authority": FILE_READ_AUTHORITY})
        except OSError as exc:
            _fail(f"{where}: cannot inspect path component.",
                  code=ErrorCode.EXECUTION_ERROR, category=ErrorCategory.EXECUTION,
                  payload={"where": where, "detail": type(exc).__name__})
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        _fail(f"{where}: file not found.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION, payload={"where": where})
    except OSError as exc:
        _fail(f"{where}: file is not accessible.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION, payload={"where": where, "detail": type(exc).__name__})
    # Final containment check using real paths.
    try:
        resolved.relative_to(root)
    except ValueError:
        _fail(f"{where}: path escapes the granted File.Read scope.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
              payload={"where": where, "authority": FILE_READ_AUTHORITY})
    if not resolved.is_file():
        _fail(f"{where}: File.Read target must be a regular file.",
              code=ErrorCode.EXECUTION_ERROR, category=ErrorCategory.EXECUTION,
              payload={"where": where})
    # Defense in depth: ensure no symlink after resolve check by rechecking.
    if resolved.is_symlink():
        _fail(f"{where}: symlinks are not allowed in File.Read paths.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
              payload={"where": where, "authority": FILE_READ_AUTHORITY})
    return resolved


def read_file_bytes(scope: Any, requested: str, max_bytes: Any, where: str, *,
                    max_array_length: int) -> tuple[int, ...]:
    """Read a bounded file as bytes under an explicit scope root. Fail closed."""
    root = _scope_root(scope, where)
    if type(max_bytes) is not int:
        _fail(f"{where}: max_bytes must be i32.", code=ErrorCode.INVALID_INPUT,
              category=ErrorCategory.VALIDATION, payload={"where": where})
    if max_bytes < 0:
        _fail(f"{where}: max_bytes must be non-negative.", code=ErrorCode.INVALID_INPUT,
              category=ErrorCategory.VALIDATION, payload={"where": where})
    if max_bytes > max_array_length:
        _fail(
            f"{where}: max_bytes {max_bytes} exceeds the limit of {max_array_length}.",
            code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_array_length, "kind": "max_bytes"},
        )
    path = _resolve_scoped_path(root, requested, where)
    try:
        size = path.stat().st_size
    except OSError as exc:
        _fail(f"{where}: cannot stat file.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION, payload={"where": where, "detail": type(exc).__name__})
    if size > max_bytes:
        _fail(
            f"{where}: file size {size} exceeds max_bytes {max_bytes}.",
            code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_bytes, "kind": "file_size", "size": size},
        )
    if size > max_array_length:
        _fail(
            f"{where}: file size {size} exceeds the limit of {max_array_length}.",
            code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_array_length, "kind": "file_size"},
        )
    try:
        # Read at most max_bytes+1 to detect concurrent growth; do not trust stat alone.
        with open(path, "rb") as handle:
            data = handle.read(max_bytes + 1)
    except OSError as exc:
        _fail(f"{where}: cannot read file.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION, payload={"where": where, "detail": type(exc).__name__})
    if len(data) > max_bytes:
        _fail(
            f"{where}: file read exceeded max_bytes {max_bytes}.",
            code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
            payload={"where": where, "limit": max_bytes, "kind": "file_size"},
        )
    return tuple(data)
