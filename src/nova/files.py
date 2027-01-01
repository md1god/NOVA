"""Fail-closed host boundary for capability-gated file/audio reads.

This is a minimal S3-2 slice: File.Read only, bounded bytes, explicit host grants.
No ambient access, no path traversal, no symlink escapes, no network semantics.
"""
from __future__ import annotations

import errno
import os
import stat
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
        if (
            os.open not in getattr(os, "supports_dir_fd", set())
            or not hasattr(os, "O_NOFOLLOW")
            or not hasattr(os, "O_DIRECTORY")
        ):
            _fail(
                f"{where}: this host cannot safely inspect File.Read scope ancestors.",
                code=ErrorCode.EXECUTION_ERROR,
                category=ErrorCategory.EXECUTION,
                payload={"where": where, "authority": FILE_READ_AUTHORITY,
                         "detail": "secure_descriptor_open_unavailable"},
            )
        # Inspect the original, unresolved scope path component-by-component.
        # resolve() alone is not a security check: it silently follows symlinked parents.
        parent_fd = os.open(os.sep, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for component in root.parts[1:]:
                child_fd = os.open(
                    component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=parent_fd,
                )
                os.close(parent_fd)
                parent_fd = child_fd
        finally:
            os.close(parent_fd)
        resolved = root.resolve(strict=True)
    except NovaError:
        raise
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            _fail(
                f"{where}: File.Read scope root must contain only real directories; symlinks and non-directory components are not allowed.",
                code=ErrorCode.CAPABILITY_AUTHORITY,
                category=ErrorCategory.CAPABILITY,
                payload={"where": where, "authority": FILE_READ_AUTHORITY},
            )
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


def _open_scoped_file(root: Path, requested: str, where: str) -> tuple[int, int]:
    """Open a scoped regular file without following symlinks during traversal.

    The earlier path-resolution checks provide clear validation errors. This
    descriptor-relative walk is the security boundary: every directory and the
    final file are opened with O_NOFOLLOW, so swapping a checked component for a
    symlink cannot redirect the subsequent read outside the granted root.
    """
    if (
        os.open not in getattr(os, "supports_dir_fd", set())
        or not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_DIRECTORY")
    ):
        _fail(
            f"{where}: this host cannot safely enforce File.Read path confinement; refusing the read.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "authority": FILE_READ_AUTHORITY,
                     "detail": "secure_descriptor_open_unavailable"},
        )

    parts = Path(requested).parts
    if not parts:
        _fail(f"{where}: File.Read target must be a regular file.",
              code=ErrorCode.EXECUTION_ERROR, category=ErrorCategory.EXECUTION,
              payload={"where": where})

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
    parent_fd: int | None = None
    file_fd: int | None = None
    try:
        # Walk from the filesystem root rather than reopening a checked string
        # path. This also rejects symlink substitutions in scope-root ancestors.
        parent_fd = os.open(os.sep, directory_flags)
        for component in (*root.parts[1:], *parts[:-1]):
            child_fd = os.open(component, directory_flags, dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = child_fd

        file_fd = os.open(parts[-1], file_flags, dir_fd=parent_fd)
        file_stat = os.fstat(file_fd)
        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_nlink != 1:
            _fail(
                f"{where}: File.Read target must be a single-link regular file.",
                code=ErrorCode.EXECUTION_ERROR,
                category=ErrorCategory.EXECUTION,
                payload={"where": where},
            )
        opened_fd = file_fd
        file_fd = None
        return opened_fd, file_stat.st_size
    except FileNotFoundError:
        _fail(f"{where}: file not found.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION, payload={"where": where})
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            _fail(
                f"{where}: symlinks and non-directory path components are not allowed in File.Read paths.",
                code=ErrorCode.CAPABILITY_AUTHORITY,
                category=ErrorCategory.CAPABILITY,
                payload={"where": where, "authority": FILE_READ_AUTHORITY},
            )
        _fail(f"{where}: file is not accessible.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION,
              payload={"where": where, "detail": type(exc).__name__})
    finally:
        for descriptor in (file_fd, parent_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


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

    # Retain the lexical/real-path checks for precise diagnostics. The actual
    # read below uses descriptor-relative O_NOFOLLOW traversal to close the
    # check-then-open symlink race.
    _resolve_scoped_path(root, requested, where)
    file_fd, size = _open_scoped_file(root, requested, where)
    try:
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

        # Read at most max_bytes+1 from the already-open descriptor. This bounds
        # memory even if another process grows the file after fstat().
        data = bytearray()
        while len(data) < max_bytes + 1:
            chunk = os.read(file_fd, min(65536, max_bytes + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        if len(data) > max_bytes:
            _fail(
                f"{where}: file read exceeded max_bytes {max_bytes}.",
                code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
                payload={"where": where, "limit": max_bytes, "kind": "file_size"},
            )
        return tuple(data)
    except OSError as exc:
        _fail(f"{where}: cannot read file.", code=ErrorCode.EXECUTION_ERROR,
              category=ErrorCategory.EXECUTION,
              payload={"where": where, "detail": type(exc).__name__})
    finally:
        try:
            os.close(file_fd)
        except OSError:
            pass
