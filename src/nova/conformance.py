"""Conformance fixtures runner for NOVA v0.1.

Layout (one directory per suite root, default ``conformance/``):

  valid/NAME.nova + valid/NAME.expected.json
      expected.json: {"result": {...}, "graph": "optional", "grants": {"cap": "Authority"},
                      "trace": [values written through granted Trace.Write capabilities],
                      "inputs": {"name": value}}
  invalid/NAME.nova
      header comments: ``# expect-error: SUBSTRING`` (required), ``# grant: NAME=Authority`` and
      ``# inputs: {"name": value}`` (JSON, optional)

A backend is conformant for a case when it produces the expected result and trace (valid) or
raises ``NovaError`` containing the substring (invalid). Pass your own ``execute`` callable
with the signature ``execute(module, graph_name, capabilities, inputs) -> dict`` to test another backend.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .core import Capability, NovaError, execute_module, load_module
from .json_limits import preflight_json_tokens

MAX_FIXTURE_FILE_BYTES = 64 * 1024 * 1024


def _read_fixture_text(path: Path) -> str:
    """Read one fixture file with a byte cap before UTF-8 decoding."""
    with path.open("rb") as handle:
        data = handle.read(MAX_FIXTURE_FILE_BYTES + 1)
    if len(data) > MAX_FIXTURE_FILE_BYTES:
        raise ValueError(f"{path.name}: fixture file exceeds {MAX_FIXTURE_FILE_BYTES} bytes")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{path.name}: fixture file is not valid UTF-8") from None


class Skipped(Exception):
    """The backend declares the case outside its supported subset (counted separately, never a pass)."""


Executor = Callable[..., dict]  # execute(module, graph_name, capabilities, inputs)


@dataclass
class Case:
    name: str
    kind: str  # "valid" | "invalid"
    path: Path
    expected: dict[str, Any] = field(default_factory=dict)


def load_cases(root: Path | str) -> list[Case]:
    root = Path(root)
    cases: list[Case] = []
    for source in sorted((root / "valid").glob("*.nova")):
        sidecar = source.with_suffix(".expected.json")
        if not sidecar.exists():
            raise AssertionError(f"{source.name}: missing {sidecar.name}")
        expected_text = _read_fixture_text(sidecar)
        preflight_json_tokens(expected_text, f"conformance sidecar {sidecar.name}")
        expected = json.loads(expected_text)
        if not isinstance(expected, dict):
            raise ValueError(f"{sidecar.name}: expected JSON object")
        if not isinstance(expected.get("result"), dict):
            raise ValueError(f"{sidecar.name}: 'result' must be a JSON object")
        if "graph" in expected and not isinstance(expected["graph"], str):
            raise ValueError(f"{sidecar.name}: 'graph' must be a string")
        for field in ("grants", "inputs"):
            if field in expected and (
                not isinstance(expected[field], dict)
                or not all(isinstance(key, str) for key in expected[field])
                or (field == "grants" and not all(isinstance(value, str) for value in expected[field].values()))
            ):
                raise ValueError(f"{sidecar.name}: '{field}' must be a JSON object with string keys"
                                 + (" and values" if field == "grants" else ""))
        if "trace" in expected and not isinstance(expected["trace"], list):
            raise ValueError(f"{sidecar.name}: 'trace' must be a JSON array")
        cases.append(Case(source.stem, "valid", source, expected))
    for source in sorted((root / "invalid").glob("*.nova")):
        text = _read_fixture_text(source)
        match = re.search(r"^#\s*expect-error:\s*(.+?)\s*$", text, re.MULTILINE)
        if not match:
            raise AssertionError(f"{source.name}: missing '# expect-error:' header")
        grants = dict(m.groups() for m in re.finditer(r"^#\s*grant:\s*(\w+)=(\S+)\s*$", text, re.MULTILINE))
        raw_inputs = re.search(r"^#\s*inputs:\s*(.+?)\s*$", text, re.MULTILINE)
        if raw_inputs:
            preflight_json_tokens(raw_inputs.group(1), f"conformance inputs {source.name}")
            inputs = json.loads(raw_inputs.group(1))
        else:
            inputs = {}
        if not isinstance(inputs, dict):
            raise ValueError(f"{source.name}: '# inputs:' must contain a JSON object")
        cases.append(Case(source.stem, "invalid", source, {
            "error": match.group(1), "grants": grants, "inputs": inputs}))
    return cases


def main(argv: list[str] | None = None) -> int:
    """Run the fixtures against a backend: ``nova-conformance [DIR] [--backend python]``."""
    import argparse

    parser = argparse.ArgumentParser(description="Run NOVA conformance fixtures against a backend.")
    parser.add_argument("directory", nargs="?", default="conformance", help="Fixture root (default: ./conformance)")
    parser.add_argument("--backend", choices=("interpreter", "python", "wasm", "native"), default="interpreter")
    parser.add_argument("-v", "--verbose", action="store_true", help="List every case, not only failures")
    args = parser.parse_args(argv)
    try:
        fixture_directory_exists = Path(args.directory).is_dir()
    except (OSError, ValueError) as exc:
        print(f"Cannot inspect fixture directory: {exc}")
        return 2
    if not fixture_directory_exists:
        print(f"Fixture directory not found: {args.directory}")
        return 2
    try:
        cases = load_cases(args.directory)
    except (AssertionError, NovaError, OSError, ValueError, RecursionError) as exc:
        print(f"Cannot load fixtures: {exc}")
        return 2
    if not cases:
        print(f"No fixtures found under {args.directory}")
        return 2

    try:
        execute: Executor = backend_executor(args.backend)
    except ValueError as exc:
        print(exc)
        return 2
    failures = skipped = 0
    for case in cases:
        try:
            run_case(case, execute)
        except Skipped as exc:
            skipped += 1
            if args.verbose:
                print(f"skip {case.kind}/{case.name}: {exc}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {case.kind}/{case.name}: {exc}")
        else:
            if args.verbose:
                print(f"ok   {case.kind}/{case.name}")
    passed = len(cases) - failures - skipped
    if skipped:
        print(f"{passed}/{len(cases)} cases conform on backend '{args.backend}'; {skipped} skipped as "
              f"unsupported by this backend (not counted as passes); {failures} failed.")
    else:
        print(f"{passed}/{len(cases)} cases conform on backend '{args.backend}'.")
    return 1 if failures else 0


def backend_executor(backend: str) -> Executor:
    """The executor for a backend name; ``ValueError`` if its host tool is missing."""
    if backend == "interpreter":
        return execute_module
    if backend == "python":
        from .pybackend import execute_module_compiled
        return execute_module_compiled
    if backend == "wasm":
        from . import wasm
        if wasm.node_path() is None:
            raise ValueError("The wasm backend needs Node.js (`node`) on PATH.")
        return wasm.execute_module_wasm
    if backend == "native":
        from . import native
        if native.compiler_path() is None:
            raise ValueError("The native backend needs a host C compiler (`cc`) on PATH.")
        return native.execute_module_native
    raise ValueError(f"unknown backend: {backend}")


def _grants(spec: dict[str, str], trace: list[Any]) -> dict[str, Capability]:
    return {name: Capability(authority, trace.append) for name, authority in spec.items()}


def run_case(case: Case, execute: Executor = execute_module) -> None:
    """Raise AssertionError if the case does not conform."""
    trace: list[Any] = []
    grants = _grants(case.expected.get("grants", {}), trace)
    if case.kind == "valid":
        module = load_module(case.path)
        try:
            result = execute(module, case.expected.get("graph"), grants, case.expected.get("inputs", {}))
        except NovaError as exc:
            if getattr(exc, "unsupported_by_backend", False):
                raise Skipped(str(exc)) from exc
            raise
        if result != case.expected["result"]:
            raise AssertionError(f"{case.name}: result {result!r} != expected {case.expected['result']!r}")
        if "trace" in case.expected and trace != case.expected["trace"]:
            raise AssertionError(f"{case.name}: trace {trace!r} != expected {case.expected['trace']!r}")
        return
    try:
        module = load_module(case.path)
        execute(module, None, grants, case.expected.get("inputs", {}))
    except NovaError as exc:
        if getattr(exc, "unsupported_by_backend", False):
            raise Skipped(str(exc)) from exc
        if case.expected["error"] not in str(exc):
            raise AssertionError(f"{case.name}: error {str(exc)!r} lacks {case.expected['error']!r}") from exc
        return
    raise AssertionError(f"{case.name}: expected a NovaError but execution succeeded")


if __name__ == "__main__":
    raise SystemExit(main())
