"""Deterministic NOVA Text formatter (U7-1 slice)."""
from __future__ import annotations

import re

from .text import parse_text
from .core import validate_module


def _split_comment(line: str) -> tuple[str, str | None]:
    # split on first # not inside double quotes
    in_str = False
    esc = False
    for i, ch in enumerate(line):
        if in_str:
            if esc:
                esc = False
            elif ch == '\\\\':
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == '#':
                return line[:i], line[i:]
    return line, None


def _normalize_comment(comment: str) -> str:
    if comment.startswith('##'):
        rest = comment[2:]
        if rest == '':
            return '##'
        if rest.startswith(' '):
            # normalize to single space
            return '## ' + rest.lstrip()
        return '## ' + rest
    if comment.startswith('#'):
        rest = comment[1:]
        if rest == '':
            return '#'
        if rest.startswith(' '):
            return '# ' + rest.lstrip()
        return '# ' + rest
    return comment


def _format_code(code: str) -> str:
    # collapse whitespace outside quotes
    out = []
    in_str = False
    esc = False
    prev_space = False
    for ch in code:
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == '\\\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            prev_space = False
            continue
        if ch in ' \t':
            if not prev_space:
                out.append(' ')
                prev_space = True
        else:
            out.append(ch)
            prev_space = False
    return ''.join(out).strip()


def format_text(source: str) -> str:
    module = parse_text(source)
    # semantic validation as existing tooling expects
    validate_module(module)
    lines = source.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if lines and lines[-1] == '':
        lines = lines[:-1]
    out = []
    in_graph = False
    for raw in lines:
        line = raw.rstrip()
        if line.strip() == '':
            out.append('')
            continue
        code, comment = _split_comment(line)
        code_stripped = code.strip()
        comment_norm = _normalize_comment(comment.strip()) if comment is not None else None

        if code_stripped == '' and comment_norm is not None:
            # comment-only line
            if in_graph:
                out.append('  ' + comment_norm)
            else:
                out.append(comment_norm)
            continue

        if code_stripped.startswith('graph ') and code_stripped.endswith('{'):
            formatted = code_stripped
            in_graph = True
        elif code_stripped == '}' and in_graph:
            formatted = '}'
            # in_graph will be turned off after appending
        elif in_graph:
            formatted = '  ' + _format_code(code_stripped)
        else:
            formatted = _format_code(code_stripped)

        if comment_norm is not None:
            if formatted == '':
                out.append(comment_norm)
            else:
                out.append(formatted + '  ' + comment_norm)
        else:
            out.append(formatted)

        if code_stripped == '}' and in_graph:
            in_graph = False

    formatted = '\n'.join(out).rstrip() + '\n'
    # ensure stable
    module2 = parse_text(formatted)
    validate_module(module2)
    return formatted
