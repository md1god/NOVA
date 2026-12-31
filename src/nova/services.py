"""Service providers: deterministic stand-ins for the capabilities a graph declares it needs.

A graph already declares the authorities it needs (``capabilities``) and the validator
rejects any effect that is not declared. This module adds the other half: a *named,
recorded provider* is bound to each need, so a test or replay supplies a fixed
implementation and the result says exactly which providers ran.

Providers available now (one per effectful operation that exists today):

* ``RecordingTrace``  authority ``Trace.Write``: collects traced values in a list;
* ``FixtureFiles``    authority ``File.Read``: serves a fixed set of files from a private
  temporary directory.

* ``FixedClock``      authority ``Clock.Read``: one fixed time;
* ``SeededRandom``    authority ``Random.Read``: a reproducible sequence (not for secrets).

A provider record is evidence of what ran, not a sandbox: real host access stays behind
the explicit capability grant.
"""
from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping

from .core import Capability, NovaError, default_graph_name, execute_module, load_module, release_capabilities
from .errors import ErrorCategory, ErrorCode
from .files import FILE_READ_AUTHORITY
from .receipt import canonical

MAX_FIXTURE_FILES = 256
MAX_FIXTURE_BYTES = 4_000_000
TRACE_AUTHORITY = "Trace.Write"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RecordingTrace:
    name = "recording-trace"
    version = 1
    authority = TRACE_AUTHORITY

    def __init__(self) -> None:
        self.values: list[Any] = []

    def config(self) -> dict[str, Any]:
        return {}

    def open(self) -> Capability:
        return Capability(self.authority, self.values.append)

    def close(self) -> None:
        pass


class FixtureFiles:
    name = "fixture-files"
    version = 1
    authority = FILE_READ_AUTHORITY

    def __init__(self, files: Mapping[str, bytes]) -> None:
        if not isinstance(files, Mapping):
            raise NovaError("Fixture files must be a mapping of relative paths to bytes.",
                            code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
        if len(files) > MAX_FIXTURE_FILES:
            raise NovaError("Fixture files exceed the provider limits.", code=ErrorCode.LIMIT_EXCEEDED,
                            category=ErrorCategory.VALIDATION)
        clean: dict[str, bytes] = {}
        total_bytes = 0
        for path, data in files.items():
            if not isinstance(path, str) or not path or "\0" in path:
                raise NovaError(f"Fixture file {path!r} must be a relative path with bytes content.",
                                code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
            try:
                path.encode("utf-8")
            except UnicodeEncodeError:
                raise NovaError(f"Fixture file {path!r} must be a relative path with bytes content.",
                                code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION) from None
            parts = path.split("/")
            if (
                "\\" in path
                or ":" in path
                or path.startswith("/")
                or not parts
                or any(part in ("", ".", "..") for part in parts)
                or PurePosixPath(path).as_posix() != path
            ):
                raise NovaError(f"Fixture file {path!r} must be a canonical relative POSIX path.",
                                code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
            if not isinstance(data, (bytes, bytearray)):
                raise NovaError(f"Fixture file {path!r} must be a relative path with bytes content.",
                                code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
            total_bytes += len(data)
            if total_bytes > MAX_FIXTURE_BYTES:
                raise NovaError("Fixture files exceed the provider limits.", code=ErrorCode.LIMIT_EXCEEDED,
                                category=ErrorCategory.VALIDATION)
            clean[path] = bytes(data)
        file_paths = set(clean)
        for fixture_path in file_paths:
            parts = fixture_path.split("/")
            for index in range(1, len(parts)):
                parent = "/".join(parts[:index])
                if parent in file_paths:
                    raise NovaError(
                        f"Fixture path {fixture_path!r} conflicts with file {parent!r}.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION,
                    )
        self.files = clean
        self._dir: tempfile.TemporaryDirectory[str] | None = None

    def config(self) -> dict[str, Any]:
        return {"files": {path: hashlib.sha256(data).hexdigest() for path, data in sorted(self.files.items())}}

    def open(self) -> Capability:
        self.close()
        self._dir = tempfile.TemporaryDirectory(prefix="nova-fixture-")
        root = Path(self._dir.name).resolve()
        for path, data in sorted(self.files.items()):
            target = root.joinpath(*path.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return Capability(self.authority, scope=str(root))

    def close(self) -> None:
        if self._dir is not None:
            self._dir.cleanup()
            self._dir = None


class FixedClock:
    """A clock that always returns the configured time (milliseconds)."""
    name = "fixed-clock"
    version = 1
    authority = "Clock.Read"

    def __init__(self, now_ms: int) -> None:
        self.now_ms = _u64(now_ms, "now_ms")

    def config(self) -> dict[str, Any]:
        return {"now_ms": str(self.now_ms)}

    def open(self) -> Capability:
        return Capability(self.authority, lambda _request: self.now_ms)

    def close(self) -> None:
        pass


class SeededRandom:
    """Reproducible values: SHA-256(seed, counter). Not for keys or secrets."""
    name = "seeded-random"
    version = 1
    authority = "Random.Read"

    def __init__(self, seed: int) -> None:
        self.seed = _u64(seed, "seed")
        self._count = 0

    def config(self) -> dict[str, Any]:
        return {"seed": str(self.seed)}

    def _next(self, _request: Any) -> int:
        block = hashlib.sha256(f"nova.seeded-random/1:{self.seed}:{self._count}".encode("ascii")).digest()
        self._count += 1
        return int.from_bytes(block[:8], "big")

    def open(self) -> Capability:
        self._count = 0
        return Capability(self.authority, self._next)

    def close(self) -> None:
        pass


def _u64(value: int, label: str) -> int:
    if type(value) is not int or not 0 <= value < 2**64:
        raise NovaError(f"{label} must be a u64.", code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    return value


def needs(module: dict[str, Any], graph: str | None = None) -> dict[str, str]:
    """The capability name -> authority map the selected graph declares."""
    graphs = {item["name"]: item for item in module.get("graphs", [])}
    name = default_graph_name(list(graphs)) if graph is None else graph
    if name not in graphs:
        raise NovaError(f"Unknown graph {name!r}.", code=ErrorCode.UNKNOWN_GRAPH,
                        category=ErrorCategory.VALIDATION)
    return dict(graphs[name].get("capabilities", {}))



def _provider_metadata(capability: str, provider: Any) -> dict[str, Any]:
    """Capture provider identity and lifecycle callables before running provider code."""
    try:
        authority = provider.authority
        name = provider.name
        version = provider.version
        config_fn = provider.config
        open_fn = provider.open
        close_fn = provider.close
    except Exception:
        raise NovaError(
            "Provider metadata must define name, version, authority, config, open, and close.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={"capability": capability},
        ) from None

    if (
        not isinstance(capability, str) or not capability
        or not isinstance(authority, str) or not authority
        or not isinstance(name, str) or not name
        or type(version) is not int or version < 1
        or not callable(config_fn) or not callable(open_fn) or not callable(close_fn)
    ):
        raise NovaError(
            "Provider metadata must define a non-empty name/authority, a positive integer version, "
            "and callable config/open/close methods.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={"capability": capability if isinstance(capability, str) else ""},
        )

    return {
        "authority": authority,
        "name": name,
        "version": version,
        "config_fn": config_fn,
        "open_fn": open_fn,
        "close_fn": close_fn,
    }


def _provider_record_from_metadata(
    capability: str, metadata: Mapping[str, Any]
) -> dict[str, Any]:
    try:
        config = metadata["config_fn"]()
        if not isinstance(config, Mapping):
            raise TypeError("provider config must be a mapping")
        config_sha256 = _sha(canonical(dict(config)))
    except Exception:
        raise NovaError(
            "Provider config must return a canonicalizable mapping.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={"capability": capability},
        ) from None

    return {
        "capability": capability,
        "authority": metadata["authority"],
        "provider": metadata["name"],
        "version": metadata["version"],
        "config_sha256": config_sha256,
    }


def provider_record(capability: str, provider: Any) -> dict[str, Any]:
    """Validate and snapshot provider identity/configuration before it can run."""
    metadata = _provider_metadata(capability, provider)
    return _provider_record_from_metadata(capability, metadata)


def _close_provider_resources(
    grants: Mapping[str, Capability],
    close_methods: Mapping[str, Callable[[], Any]],
    names: list[str],
    *,
    suppress_errors: bool,
) -> None:
    """Attempt every grant/provider cleanup, preserving execution errors when requested."""
    first_error: Exception | None = None
    try:
        release_capabilities(grants)
    except Exception as error:
        first_error = error
    for name in sorted(names):
        try:
            close_methods[name]()
        except Exception as error:
            if first_error is None:
                first_error = error
    if first_error is not None and not suppress_errors:
        raise first_error


def run_with_providers(module: dict[str, Any] | str | Path, providers: Mapping[str, Any],
                       inputs: Mapping[str, Any] | None = None, graph: str | None = None,
                       execute: Callable[..., dict[str, Any]] = execute_module) -> dict[str, Any]:
    """Run a graph with one provider per declared need.

    Every need must be provided with a matching authority, and every provider must answer a
    need; otherwise nothing runs. Returns the outputs and the provider records, plus a digest
    of the records so a replay can check it used the same providers.
    """
    if not isinstance(providers, Mapping):
        raise NovaError("Providers must be a mapping keyed by declared capability names.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    try:
        supplied = dict(providers)
    except Exception:
        raise NovaError("Providers must be a readable mapping.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION) from None
    if any(not isinstance(name, str) or not name for name in supplied):
        raise NovaError("Provider keys must be non-empty capability-name strings.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)

    loaded = load_module(module) if not isinstance(module, dict) else module
    declared = needs(loaded, graph)

    extra = sorted(set(supplied) - set(declared))
    if extra:
        raise NovaError(f"Providers given for capabilities the graph does not need: {', '.join(extra)}.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION,
                        payload={"unused": extra})

    # Capture every provider object and lifecycle callable before invoking any provider code.
    metadata_by_name: dict[str, dict[str, Any]] = {}
    for name, authority in declared.items():
        provider = supplied.get(name)
        if provider is None:
            raise NovaError(f"No provider for needed capability {name} ({authority}).",
                            code=ErrorCode.CAPABILITY_MISSING, category=ErrorCategory.CAPABILITY,
                            payload={"capability": name, "authority": authority})
        metadata = _provider_metadata(name, provider)
        if metadata["authority"] != authority:
            raise NovaError(
                f"Provider {metadata['name']} carries {metadata['authority']}, but {name} needs {authority}.",
                code=ErrorCode.CAPABILITY_AUTHORITY, category=ErrorCategory.CAPABILITY,
                payload={"capability": name, "expected": authority, "actual": metadata["authority"]},
            )
        metadata_by_name[name] = metadata

    records_by_name = {
        name: _provider_record_from_metadata(name, metadata)
        for name, metadata in metadata_by_name.items()
    }
    open_methods = {name: metadata["open_fn"] for name, metadata in metadata_by_name.items()}
    close_methods = {name: metadata["close_fn"] for name, metadata in metadata_by_name.items()}

    grants: dict[str, Capability] = {}
    attempted: list[str] = []
    try:
        for name, authority in declared.items():
            attempted.append(name)
            grant = open_methods[name]()
            if not isinstance(grant, Capability):
                raise NovaError(
                    f"Provider {name} did not return a Capability handle.",
                    code=ErrorCode.INVALID_INPUT,
                    category=ErrorCategory.VALIDATION,
                    payload={"capability": name},
                )
            grants[name] = grant
            if grant.authority != authority:
                raise NovaError(
                    f"Provider {name} opened authority {grant.authority}, expected {authority}.",
                    code=ErrorCode.CAPABILITY_AUTHORITY,
                    category=ErrorCategory.CAPABILITY,
                    payload={"capability": name, "expected": authority, "actual": grant.authority},
                )
        outputs = execute(loaded, graph, grants, dict(inputs or {}))
    except BaseException:
        # Preserve the original opening/execution failure, but never skip other cleanup.
        _close_provider_resources(grants, close_methods, attempted, suppress_errors=True)
        raise
    else:
        _close_provider_resources(grants, close_methods, attempted, suppress_errors=False)

    records = [records_by_name[name] for name in sorted(declared)]
    return {"outputs": outputs, "providers": records, "providers_sha256": _sha(canonical(records))}


PROVIDED_FORMAT = "nova.provided-receipt/0.1"


def make_provided_receipt(module: dict[str, Any] | str | Path, providers: Mapping[str, Any],
                          inputs: Mapping[str, Any] | None = None, graph: str | None = None) -> dict[str, Any]:
    """Run with providers and record which ones ran, with the module, inputs and outputs.

    This is a separate format: ``nova.receipt`` 0.1 to 0.3 are unchanged.
    """
    loaded = load_module(module) if not isinstance(module, dict) else module
    supplied = dict(inputs or {})
    run = run_with_providers(loaded, providers, supplied, graph)
    body = {"format": PROVIDED_FORMAT, "graph": graph, "module": loaded, "inputs": supplied, **run}
    return {**body, "sha256": _sha(canonical(body))}


def verify_provided_receipt(receipt: Any, providers: Mapping[str, Any]) -> list[str]:
    """Replay with ``providers``; an empty list means same providers and same outputs."""
    if not isinstance(receipt, dict) or receipt.get("format") != PROVIDED_FORMAT:
        return [f"Not a {PROVIDED_FORMAT} receipt."]
    try:
        replay = make_provided_receipt(receipt["module"], providers, receipt["inputs"], receipt["graph"])
        if canonical(replay) != canonical(receipt):
            return [f"Replay differs from the receipt in: {', '.join(sorted(k for k in set(replay) | set(receipt) if replay.get(k) != receipt.get(k)))}."]
    except (NovaError, KeyError, TypeError) as error:
        return [f"Replay failed: {error}"]
    return []
