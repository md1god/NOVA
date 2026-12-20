"""Conformance fixtures runner for NOVA v0.1.

Layout (one directory per suite root, default ``conformance/``):

  valid/NAME.nova + valid/NAME.expected.json
      expected.json: {"result": {...}, "graph": "optional", "grants": {"cap": "Authority"},
                      "trace": [values written through granted Trace.Write capabilities]}
  invalid/NAME.nova
      header comments: ``# expect-error: SUBSTRING`` (required), ``# grant: NAME=Authority`` (optional)

A backend is conformant for a case when it produces the expected result and trace (valid) or
raises ``NovaError`` containing the substring (invalid). Pass your own ``execute`` callable
with the signature ``execute(module, graph_name, capabilities) -> dict`` to test another backend.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .core import Capability, NovaError, execute_module, load_module

Executor = Callable[[dict, "str | None", dict], dict]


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
        cases.append(Case(source.stem, "valid", source, json.loads(sidecar.read_text(encoding="utf-8"))))
    for source in sorted((root / "invalid").glob("*.nova")):
        text = source.read_text(encoding="utf-8")
        match = re.search(r"^#\s*expect-error:\s*(.+?)\s*$", text, re.MULTILINE)
        if not match:
            raise AssertionError(f"{source.name}: missing '# expect-error:' header")
        grants = dict(m.groups() for m in re.finditer(r"^#\s*grant:\s*(\w+)=(\S+)\s*$", text, re.MULTILINE))
        cases.append(Case(source.stem, "invalid", source, {"error": match.group(1), "grants": grants}))
    return cases


def _grants(spec: dict[str, str], trace: list[Any]) -> dict[str, Capability]:
    return {name: Capability(authority, trace.append) for name, authority in spec.items()}


def run_case(case: Case, execute: Executor = execute_module) -> None:
    """Raise AssertionError if the case does not conform."""
    trace: list[Any] = []
    grants = _grants(case.expected.get("grants", {}), trace)
    if case.kind == "valid":
        module = load_module(case.path)
        result = execute(module, case.expected.get("graph"), grants)
        if result != case.expected["result"]:
            raise AssertionError(f"{case.name}: result {result!r} != expected {case.expected['result']!r}")
        if "trace" in case.expected and trace != case.expected["trace"]:
            raise AssertionError(f"{case.name}: trace {trace!r} != expected {case.expected['trace']!r}")
        return
    try:
        module = load_module(case.path)
        execute(module, None, grants)
    except NovaError as exc:
        if case.expected["error"] not in str(exc):
            raise AssertionError(f"{case.name}: error {str(exc)!r} lacks {case.expected['error']!r}") from exc
        return
    raise AssertionError(f"{case.name}: expected a NovaError but execution succeeded")
