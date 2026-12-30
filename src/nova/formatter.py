"""Canonical formatter for the deliberately small NOVA Text v0.1 syntax.

Formatting is semantics-preserving: input is parsed and validated as the existing
Core Graph before any normalized text is returned. This module does not define a
second parser or execution model. Documentation comments (``##``) are rendered in
the canonical ``## text`` form; plain ``#`` comments are preserved verbatim.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import sys
import tempfile

from .core import validate_module
from .errors import NovaError
from .text import _strip_comment, parse_text


def _normalize_comment(comment: str) -> str:
    """Render a ``##`` documentation comment canonically; leave plain comments alone."""
    if comment.startswith("##"):
        body = comment[2:].strip()
        return "##" + (" " + body if body else "")
    return comment


def format_text(source: str) -> str:
    """Return idempotently formatted NOVA Text, rejecting invalid source."""
    module = parse_text(source)
    validate_module(module)
    output: list[str] = []
    repeat_depth = 0
    in_graph = False
    for raw in source.splitlines():
        code = _strip_comment(raw)
        comment = _normalize_comment(raw[len(code):].strip())
        stripped = code.strip()
        suffix = "  " + comment if comment else ""
        if not stripped:
            if comment:
                prefix = "  " * (1 + repeat_depth) if in_graph else ""
                output.append(prefix + comment)
            elif output and output[-1] != "":
                output.append("")
            continue
        if stripped.startswith("module "):
            in_graph = False
            repeat_depth = 0
            output.append(stripped + suffix)
            continue
        if stripped.startswith("graph ") and stripped.endswith("{"):
            in_graph = True
            repeat_depth = 0
            output.append(stripped + suffix)
            continue
        if stripped == "}":
            if in_graph and repeat_depth:
                repeat_depth -= 1
                output.append("  " * (1 + repeat_depth) + "}" + suffix)
            else:
                output.append("}" + suffix)
                in_graph = False
            continue
        if in_graph:
            output.append("  " * (1 + repeat_depth) + stripped + suffix)
            if stripped.startswith("repeat ") and stripped.endswith("{"):
                repeat_depth += 1
        else:
            output.append(stripped + suffix)
    while output and output[-1] == "":
        output.pop()
    return "\n".join(output) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Format and validate NOVA Text v0.1.")
    parser.add_argument("path", nargs="?", default="-", help="source file, or - for stdin")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 when formatting changes are needed")
    mode.add_argument("--in-place", action="store_true", help="atomically replace the source file")
    args = parser.parse_args(argv)
    try:
        path = None if args.path == "-" else Path(args.path)
        source = sys.stdin.read() if path is None else path.read_text(encoding="utf-8")
        formatted = format_text(source)
        if args.check:
            if formatted != source:
                print(f"{args.path}: NOVA Text is not formatted", file=sys.stderr)
                return 1
            return 0
        if args.in_place:
            if path is None:
                parser.error("--in-place requires a file path")
            fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                    stream.write(formatted)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
            except BaseException:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
                raise
        else:
            sys.stdout.write(formatted)
        return 0
    except (OSError, UnicodeError, NovaError) as error:
        print(f"nova-format: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
