"""NOVA core operations exposing stdlib/platform APIs (U5-2).

Each operation is capability-gated and declared in the Core effect registry.
Network operations are confined to loopback; SQLite paths are confined to an
absolute capability scope directory.
"""
from __future__ import annotations

import json
import errno
import os
import stat
from pathlib import Path
from urllib.parse import unquote
from typing import Any

from . import platform_apis
from .errors import ErrorCategory, ErrorCode, NovaError

NETWORK_AUTHORITY = "Network.Client"
CONCURRENCY_AUTHORITY = "Concurrency.Spawn"
DATABASE_AUTHORITY = "Database.ReadWrite"
PLATFORM_AUTHORITY = "Platform.Info"

PLATFORM_OPS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "core.net.tcp.echo": (("message",), ("bytes",), "bytes"),
    "core.net.http.get": (("path",), ("str",), "str"),
    "core.async.map": (("items", "transform"), ("str", "str"), "str"),
    "core.concurrent.map": (("items", "transform", "workers"), ("str", "str", "i32"), "str"),
    "core.db.sqlite.roundtrip": (("path", "key", "value"), ("str", "str", "str"), "str"),
    "core.platform.info": ((), (), "str"),
}

PLATFORM_EFFECTS: dict[str, dict[str, Any]] = {
    "core.net.tcp.echo": {"effects": ("network.client",), "requires": NETWORK_AUTHORITY},
    "core.net.http.get": {"effects": ("network.client",), "requires": NETWORK_AUTHORITY},
    "core.async.map": {"effects": ("concurrency.spawn",), "requires": CONCURRENCY_AUTHORITY},
    "core.concurrent.map": {"effects": ("concurrency.spawn",), "requires": CONCURRENCY_AUTHORITY},
    "core.db.sqlite.roundtrip": {"effects": ("database.readwrite",), "requires": DATABASE_AUTHORITY},
    "core.platform.info": {"effects": ("platform.info",), "requires": PLATFORM_AUTHORITY},
}

_TRANSFORMS = {
    "double": lambda value: value * 2,
    "increment": lambda value: value + 1,
    "square": lambda value: value * value,
}

INT32_MIN = -(2 ** 31)
INT32_MAX = 2 ** 31 - 1


def _fail(message: str, *, code: str = ErrorCode.INVALID_INPUT,
          category: str = ErrorCategory.VALIDATION) -> None:
    raise NovaError(message, code=code, category=category)


def _require_loopback_scope(grant: Any, where: str) -> None:
    if getattr(grant, "scope", None) != "loopback":
        _fail(
            f"{where}: {NETWORK_AUTHORITY} capability requires scope 'loopback'.",
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
        )


def _require_authority(grant: Any, authority: str, where: str) -> None:
    if getattr(grant, 'authority', None) != authority or getattr(grant, 'revoked', False):
        _fail(
            f'{where}: operation requires an active {authority} capability.',
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
        )

def _parse_items(raw: Any, where: str) -> list[int]:
    if not isinstance(raw, str) or len(raw) > 16_384:
        _fail(f"{where}: items must be a JSON string of at most 16384 characters.",
              code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE)
    try:
        raw_size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        _fail(f"{where}: items contains invalid Unicode.")
    if raw_size > 16_384:
        _fail(f"{where}: items exceeds 16384 UTF-8 bytes.",
              code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE)
    try:
        value = json.loads(raw, parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)))
    except (json.JSONDecodeError, ValueError):
        _fail(f"{where}: items is not valid finite JSON.")
    if not isinstance(value, list):
        _fail(f"{where}: items must be a JSON array.")
    if len(value) > 256:
        _fail(f"{where}: items exceeds the limit of 256.", code=ErrorCode.LIMIT_EXCEEDED,
              category=ErrorCategory.RESOURCE)
    out: list[int] = []
    for index, item in enumerate(value):
        if type(item) is not int or not INT32_MIN <= item <= INT32_MAX:
            _fail(f"{where}: items[{index}] must be an i32.")
        out.append(item)
    return out


def _transform(name: Any, where: str):
    if not isinstance(name, str) or name not in _TRANSFORMS:
        _fail(f"{where}: unknown transform {name!r}.")
    return _TRANSFORMS[name]


def _scoped_db_target(scope: Any, requested: Any, where: str) -> int:
    """Open and pin a scoped SQLite inode with descriptor-relative no-follow traversal.

    SQLite uses MEMORY journaling in the fd-based helper, so it never follows adjacent
    pathname-based -wal, -shm, or -journal files.
    """
    if not isinstance(scope, str) or not scope:
        _fail(
            f"{where}: {DATABASE_AUTHORITY} capability requires an explicit scope directory.",
            code=ErrorCode.CAPABILITY_MISSING,
            category=ErrorCategory.CAPABILITY,
        )
    root = Path(scope)
    if not root.is_absolute():
        _fail(f"{where}: database scope must be an absolute directory.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    if (not isinstance(requested, str) or not requested or "\x00" in requested
            or requested.startswith("/") or "\\" in requested or ":" in requested):
        _fail(f"{where}: database path must be a relative POSIX path inside the scope.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    parts = requested.split("/")
    if any(part in ("", ".", "..") for part in parts):
        _fail(f"{where}: database path traversal is not allowed.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    if (os.open not in getattr(os, "supports_dir_fd", set())
            or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY")):
        _fail(f"{where}: host cannot safely open a scoped SQLite file.",
              code=ErrorCode.EXECUTION_ERROR, category=ErrorCategory.EXECUTION)
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
    parent_fd = None
    db_fd = None
    try:
        parent_fd = os.open(os.sep, dir_flags)
        for component in (*root.parts[1:], *parts[:-1]):
            child = os.open(component, dir_flags, dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = child
        db_fd = os.open(parts[-1], file_flags, 0o600, dir_fd=parent_fd)
        info = os.fstat(db_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            _fail(f"{where}: SQLite target must be a single-link regular file.",
                  code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
        for suffix in ("-wal", "-shm", "-journal"):
            try:
                side_fd = os.open(parts[-1] + suffix, os.O_RDONLY | os.O_NOFOLLOW |
                                  getattr(os, "O_NONBLOCK", 0), dir_fd=parent_fd)
            except FileNotFoundError:
                continue
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                    _fail(f"{where}: SQLite sidecars must not be symlinks.",
                          code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
                raise
            else:
                try:
                    side_info = os.fstat(side_fd)
                    if not stat.S_ISREG(side_info.st_mode) or side_info.st_nlink != 1:
                        _fail(f"{where}: SQLite sidecars must be single-link regular files.",
                              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
                    _fail(f"{where}: pre-existing SQLite sidecars are not allowed.",
                          code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
                finally:
                    os.close(side_fd)
        result = db_fd
        db_fd = None
        return result
    except FileNotFoundError:
        _fail(f"{where}: database scope or parent directory does not exist.",
              code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            _fail(f"{where}: symlinks and non-directory components are not allowed in database paths.",
                  code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
        _fail(f"{where}: database path is not safely accessible ({type(exc).__name__}).",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    finally:
        for descriptor in (db_fd, parent_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


def _short_text(value: Any, label: str, where: str, limit: int = 1024) -> str:
    if not isinstance(value, str) or len(value) > limit or "\x00" in value:
        _fail(f"{where}: {label} must be a string of at most {limit} characters.")
    return value



def _receipt_replay_result(op: str, args: list[Any], grant: Any, where: str) -> Any:
    """Deterministic in-memory substitutes used only by receipt creation/replay."""
    if op == "core.net.tcp.echo":
        message = args[0]
        if (not isinstance(message, (tuple, list)) or len(message) > 4096
                or any(type(item) is not int or not 0 <= item <= 255 for item in message)):
            _fail(f"{where}: message must contain at most 4096 byte values in [0, 255].")
        return tuple(message)
    if op == "core.net.http.get":
        path = args[0]
        decoded_path = unquote(path) if isinstance(path, str) else ""
        if (not isinstance(path, str) or not path.startswith("/") or path.startswith("//")
                or len(path) > 256 or any(ch in path + decoded_path for ch in
                    (chr(13), chr(10), chr(9), " ", chr(0), "#", "?", chr(92)))
                or any(part in (".", "..") for part in decoded_path.split("/"))):
            _fail(f"{where}: invalid safe loopback HTTP path.")
        return json.dumps({"ok": True, "path": path}, sort_keys=True, separators=(",", ":"))
    if op in ("core.async.map", "core.concurrent.map"):
        items = _parse_items(args[0], where)
        transform = _transform(args[1], where)
        if op == "core.concurrent.map":
            workers = args[2]
            if type(workers) is not int or not 1 <= workers <= 8:
                _fail(f"{where}: workers must be an integer in [1, 8].")
        results = [transform(item) for item in items]
        if any(type(value) is not int or not INT32_MIN <= value <= INT32_MAX for value in results):
            _fail(f"{where}: simulated result is not an i32.")
        return json.dumps(results, separators=(",", ":"))
    if op == "core.db.sqlite.roundtrip":
        path = args[0]
        if (not isinstance(path, str) or not path or path.startswith("/")
                or "\\" in path or ":" in path or "\x00" in path
                or any(part in ("", ".", "..") for part in path.split("/"))):
            _fail(f"{where}: invalid relative database path for receipt replay.")
        key = _short_text(args[1], "key", where)
        value = _short_text(args[2], "value", where)
        state = getattr(grant, "receipt_state", None)
        if not isinstance(state, dict):
            _fail(f"{where}: receipt replay state is not available.")
        database = state.setdefault(path, {})
        database[key] = value
        return database[key]
    if op == "core.platform.info":
        return json.dumps(platform_apis.stable_platform_info(), sort_keys=True, separators=(",", ":"))
    _fail(f"{where}: unsupported receipt replay operation {op!r}.",
          code=ErrorCode.UNSUPPORTED_OPERATION, category=ErrorCategory.UNSUPPORTED)

def evaluate(op: str, args: list[Any], grant: Any, where: str, max_array_length: int) -> Any:
    effect = PLATFORM_EFFECTS.get(op)
    if effect is None:
        _fail(f"{where}: unsupported platform operation {op!r}.",
              code=ErrorCode.UNSUPPORTED_OPERATION, category=ErrorCategory.UNSUPPORTED)
    _require_authority(grant, effect["requires"], where)
    if getattr(grant, "receipt_replay", False):
        return _receipt_replay_result(op, args, grant, where)
    if op == "core.net.tcp.echo":
        _require_loopback_scope(grant, where)
        message = args[0]
        if not isinstance(message, (tuple, list)):
            _fail(f"{where}: message must be bytes.")
        limit = min(max_array_length, 4096)
        if len(message) > limit:
            _fail(f"{where}: message exceeds {limit} bytes.", code=ErrorCode.LIMIT_EXCEEDED,
                  category=ErrorCategory.RESOURCE)
        if any(type(item) is not int or not 0 <= item <= 255 for item in message):
            _fail(f"{where}: message elements must be integers in [0, 255].")
        raw = bytes(message)
        echoed = platform_apis.tcp_echo_roundtrip(raw)
        if echoed is None or len(echoed) > limit:
            _fail(f"{where}: loopback echo response exceeded limits.", code=ErrorCode.LIMIT_EXCEEDED,
                  category=ErrorCategory.RESOURCE)
        return tuple(echoed)
    if op == "core.net.http.get":
        _require_loopback_scope(grant, where)
        path = args[0]
        decoded_path = unquote(path) if isinstance(path, str) else ""
        if (not isinstance(path, str) or not path.startswith("/") or path.startswith("//")
                or len(path) > 256 or "\\" in path
                or any(ch in path for ch in ("\r", "\n", "\t", " ", "\x00", "#", "?"))
                or any(segment in (".", "..") for segment in decoded_path.split("/"))):
            _fail(f"{where}: HTTP path must be a short safe absolute loopback path without traversal, query, or fragment.")
        response = platform_apis.http_get_json(path=path)
        if response.get("status") != 200:
            _fail(f"{where}: loopback HTTP request failed.", code=ErrorCode.EXECUTION_ERROR,
                  category=ErrorCategory.EXECUTION)
        return json.dumps(response.get("body"), sort_keys=True, separators=(",", ":"))
    if op == "core.async.map":
        items = _parse_items(args[0], where)
        transform = _transform(args[1], where)
        results = platform_apis.run_async_map(transform, items)
        if any(type(v) is not int or not INT32_MIN <= v <= INT32_MAX for v in results):
            _fail(f"{where}: async result is not an i32.")
        return json.dumps(results, separators=(",", ":"))
    if op == "core.concurrent.map":
        items = _parse_items(args[0], where)
        transform = _transform(args[1], where)
        workers = args[2]
        if type(workers) is not int or not 1 <= workers <= 8:
            _fail(f"{where}: workers must be an integer in [1, 8].")
        results = platform_apis.concurrent_map(transform, items, max_workers=workers)
        if any(type(v) is not int or not INT32_MIN <= v <= INT32_MAX for v in results):
            _fail(f"{where}: concurrent result is not an i32.")
        return json.dumps(results, separators=(",", ":"))
    if op == "core.db.sqlite.roundtrip":
        target_fd = _scoped_db_target(getattr(grant, "scope", None), args[0], where)
        key = _short_text(args[1], "key", where)
        value = _short_text(args[2], "value", where)
        try:
            stored = platform_apis.db_put_get_fd(target_fd, key, value)
        finally:
            os.close(target_fd)
        if stored is None:
            _fail(f"{where}: database roundtrip failed.", code=ErrorCode.EXECUTION_ERROR,
                  category=ErrorCategory.EXECUTION)
        return stored
    if op == "core.platform.info":
        info = platform_apis.stable_platform_info()
        return json.dumps(info, sort_keys=True, separators=(",", ":"))
    _fail(f"{where}: unsupported platform operation {op!r}.", code=ErrorCode.UNSUPPORTED_OPERATION,
          category=ErrorCategory.UNSUPPORTED)
