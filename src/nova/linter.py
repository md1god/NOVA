"""Validation-first linter for NOVA Text v0.1.

The linter reports syntax/semantic errors from the canonical parser and validator,
plus non-semantic whitespace diagnostics. It never repairs source or executes a graph.
"""
from __future__ import annotations
from dataclasses import dataclass
import re

from .core import validate_module
from .errors import NovaError
from .text import parse_text


@dataclass(frozen=True)
class Diagnostic:
    line: int
    severity: str
    code: str
    message: str

    def to_dict(self) -> dict[str, object]:
        return {"line": self.line, "severity": self.severity,
                "code": self.code, "message": self.message}


_LINE = re.compile(r"\bline\s+(\d+)\b", re.IGNORECASE)
MAX_DIAGNOSTICS = 8192


def _error_line(message: str) -> int:
    match = _LINE.search(message)
    return int(match.group(1)) if match else 1


def lint_text(source: str) -> list[Diagnostic]:
    """Return ordered diagnostics; parser/validator errors are never downgraded."""
    try:
        module = parse_text(source)
        validate_module(module)
    except NovaError as error:
        message = str(error)
        return [Diagnostic(_error_line(message), "error", "nova.validation", message)]

    diagnostics: list[Diagnostic] = []

    def add(diagnostic: Diagnostic) -> bool:
        # Reserve one slot for an explicit truncation marker. The cap is applied
        # while scanning, before constructing an unbounded diagnostics list.
        if len(diagnostics) >= MAX_DIAGNOSTICS - 1:
            diagnostics.append(Diagnostic(
                diagnostic.line,
                "warning",
                "nova.diagnosticsTruncated",
                f"Additional diagnostics omitted after the {MAX_DIAGNOSTICS}-diagnostic limit.",
            ))
            return False
        diagnostics.append(diagnostic)
        return True

    for number, line in enumerate(source.splitlines(), start=1):
        if line.endswith((" ", "\t")):
            if not add(Diagnostic(number, "warning", "nova.trailing-whitespace",
                                  "Remove trailing whitespace.")):
                return diagnostics
        if "\t" in line[: len(line) - len(line.lstrip())]:
            if not add(Diagnostic(number, "warning", "nova.tabs",
                                  "Use spaces for NOVA Text indentation.")):
                return diagnostics
    return diagnostics
