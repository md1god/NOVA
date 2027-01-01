"""NOVA core operations exposing stdlib/platform APIs (U5-2).

Each operation is capability-gated and declared in the Core effect registry.
Network operations are confined to loopback; SQLite paths are confined to an
absolute capability scope directory.
"""
from __future__ import annotations

import json
from pathlib import Path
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


def _parse_items(raw: Any, where: str) -> list[int]:
    if not isinstance(raw, str):
        _fail(f"{where}: items must be a JSON string.")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        _fail(f"{where}: items is not valid JSON.")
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


def _scoped_db_target(scope: Any, requested: Any, where: str) -> str:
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
    if root.is_symlink():
        _fail(f"{where}: database scope must not be a symlink.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    try:
        resolved_root = root.resolve(strict=True)
    except OSError:
        _fail(f"{where}: database scope root is not accessible.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    if not resolved_root.is_dir():
        _fail(f"{where}: database scope root must be a directory.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    if not isinstance(requested, str) or not requested or "\x00" in requested:
        _fail(f"{where}: database path must be a non-empty string.")
    if requested.startswith("/") or "\\" in requested or ":" in requested:
        _fail(f"{where}: database path must be a relative POSIX path inside the scope.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    parts = requested.split("/")
    if any(part in ("", ".", "..") for part in parts):
        _fail(f"{where}: database path traversal is not allowed.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    candidate = resolved_root.joinpath(*parts)
    if candidate.is_symlink():
        _fail(f"{where}: database path must not be a symlink.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        _fail(f"{where}: database path escapes the granted scope.",
              code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY)
    if not resolved.parent.is_dir():
        _fail(f"{where}: database parent directory does not exist.",
              code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    return str(resolved)


def _short_text(value: Any, label: str, where: str, limit: int = 1024) -> str:
    if not isinstance(value, str) or len(value) > limit or "\x00" in value:
        _fail(f"{where}: {label} must be a string of at most {limit} characters.")
    return value


def evaluate(op: str, args: list[Any], grant: Any, where: str, max_array_length: int) -> Any:
    if op == "core.net.tcp.echo":
        _require_loopback_scope(grant, where)
        message = args[0]
        if not isinstance(message, (tuple, list)):
            _fail(f"{where}: message must be bytes.")
        limit = min(max_array_length, 4096)
        if len(message) > limit:
            _fail(f"{where}: message exceeds {limit} bytes.", code=ErrorCode.LIMIT_EXCEEDED,
                  category=ErrorCategory.RESOURCE)
        raw = bytes(message)
        echoed = platform_apis.tcp_echo_roundtrip(raw)
        if echoed is None or len(echoed) > limit:
            _fail(f"{where}: loopback echo response exceeded limits.", code=ErrorCode.LIMIT_EXCEEDED,
                  category=ErrorCategory.RESOURCE)
        return tuple(echoed)
    if op == "core.net.http.get":
        _require_loopback_scope(grant, where)
        path = args[0]
        if (not isinstance(path, str) or not path.startswith("/") or len(path) > 256
                or any(ch in path for ch in ("\r", "\n", " ", "\x00"))):
            _fail(f"{where}: HTTP path must be a short absolute path starting with '/'.")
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
        target = _scoped_db_target(getattr(grant, "scope", None), args[0], where)
        key = _short_text(args[1], "key", where)
        value = _short_text(args[2], "value", where)
        stored = platform_apis.db_put_get(target, key, value)
        if stored is None:
            _fail(f"{where}: database roundtrip failed.", code=ErrorCode.EXECUTION_ERROR,
                  category=ErrorCategory.EXECUTION)
        return stored
    if op == "core.platform.info":
        info = platform_apis.stable_platform_info()
        return json.dumps(info, sort_keys=True, separators=(",", ":"))
    _fail(f"{where}: unsupported platform operation {op!r}.", code=ErrorCode.UNSUPPORTED_OPERATION,
          category=ErrorCategory.UNSUPPORTED)
