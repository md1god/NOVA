"""Validation-first linter for NOVA Text v0.1.

The linter reports syntax/semantic errors from the canonical parser and validator,
plus non-semantic whitespace and documentation-comment diagnostics. It never repairs
source or executes a graph.

A documentation comment is a standalone comment whose text begins with ``##``.
Consecutive documentation lines form one block; the block documents the statement on
the immediately following line, otherwise it is reported as unattached.
"""
from __future__ import annotations
from dataclasses import dataclass
import re

from .core import validate_module
from .errors import NovaError
from .text import _strip_comment, parse_text


@dataclass(frozen=True)
class Diagnostic:
    line: int
    severity: str
    code: str
    message: str

    def to_dict(self) -> dict[str, object]:
        return {"line": self.line, "severity": self.severity,
                "code": self.code, "message": self.message}


@dataclass(frozen=True)
class DocComment:
    line: int
    kind: str
    target: str | None
    text: str

    def to_dict(self) -> dict[str, object]:
        return {"line": self.line, "kind": self.kind,
                "target": self.target, "text": self.text}


_LINE = re.compile(r"\bline\s+(\d+)\b", re.IGNORECASE)
MAX_DIAGNOSTICS = 8192
DOC_PREFIX = "##"
MAX_DOC_BLOCKS = 4096
MAX_DOC_LINES = 16384
MAX_DOC_TEXT_BYTES = 64 * 1024
_MODULE_TARGET = re.compile(r"^module\s+([A-Za-z_][A-Za-z0-9_]*)$")
_GRAPH_TARGET = re.compile(r"^graph\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{$")


def _error_line(message: str) -> int:
    match = _LINE.search(message)
    return int(match.group(1)) if match else 1


def _doc_text(line: str) -> str | None:
    """Return the text of a standalone ``##`` documentation line, else None."""
    code = _strip_comment(line)
    if code.strip():
        return None
    comment = line[len(code):].strip()
    if not comment.startswith(DOC_PREFIX):
        return None
    return comment[len(DOC_PREFIX):].strip()


def _documented_statement(text: str) -> tuple[str, str | None]:
    match = _MODULE_TARGET.match(text)
    if match:
        return "module", match.group(1)
    match = _GRAPH_TARGET.match(text)
    if match:
        return "graph", match.group(1)
    return "statement", None


def documentation_comments(source: str) -> list[DocComment]:
    """Extract documentation-comment blocks and the statement each one documents.

    Blocks appear in source order with 1-based start lines. A block is ``unattached``
    when the line after it is empty, a comment, or the end of the source. Raises
    ``NovaError`` when a configured block, line, or byte limit is exceeded, so a
    hostile document cannot amplify into an unbounded result.
    """
    lines = source.splitlines()
    blocks: list[DocComment] = []
    doc_lines = 0
    index = 0
    while index < len(lines):
        if _doc_text(lines[index]) is None:
            index += 1
            continue
        start = index + 1
        parts: list[str] = []
        while index < len(lines):
            part = _doc_text(lines[index])
            if part is None:
                break
            parts.append(part)
            doc_lines += 1
            if doc_lines > MAX_DOC_LINES:
                raise NovaError(
                    f"NOVA documentation comments exceed {MAX_DOC_LINES} lines."
                )
            index += 1
        body = "\n".join(parts)
        # Each character is at least one UTF-8 byte, so a long body is rejected
        # before any encoding work is done.
        if len(body) > MAX_DOC_TEXT_BYTES:
            raise NovaError(
                f"NOVA documentation comment exceeds {MAX_DOC_TEXT_BYTES} UTF-8 bytes."
            )
        try:
            body_bytes = len(body.encode("utf-8"))
        except UnicodeEncodeError:
            raise NovaError(
                "NOVA documentation comment must contain valid Unicode scalar values."
            ) from None
        if body_bytes > MAX_DOC_TEXT_BYTES:
            raise NovaError(
                f"NOVA documentation comment exceeds {MAX_DOC_TEXT_BYTES} UTF-8 bytes."
            )
        if len(blocks) >= MAX_DOC_BLOCKS:
            raise NovaError(
                f"NOVA documentation comments exceed {MAX_DOC_BLOCKS} blocks."
            )
        kind, target = "unattached", None
        if index < len(lines):
            next_code = _strip_comment(lines[index]).strip()
            if next_code:
                kind, target = _documented_statement(next_code)
        blocks.append(DocComment(start, kind, target, body))
    return blocks


def lint_text(source: str) -> list[Diagnostic]:
    """Return ordered diagnostics; parser/validator errors are never downgraded."""
    try:
        module = parse_text(source)
        validate_module(module)
    except NovaError as error:
        message = str(error)
        return [Diagnostic(_error_line(message), "error", "nova.validation", message)]

    try:
        docs = documentation_comments(source)
    except NovaError as error:
        return [Diagnostic(1, "error", "nova.documentation", str(error))]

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
    for doc in docs:
        if not doc.text:
            if not add(Diagnostic(doc.line, "warning", "nova.emptyDocComment",
                                  "Documentation comment has no text.")):
                return diagnostics
        if doc.kind == "unattached":
            if not add(Diagnostic(doc.line, "warning", "nova.unattachedDocComment",
                                  "Documentation comment is not followed by a statement.")):
                return diagnostics
    return diagnostics
