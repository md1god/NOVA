"""Deterministic NOVA Text formatter (minimal, syntax-safe slice)."""
from __future__ import annotations

from .text import parse_text


def format_text(source: str) -> str:
    """Format NOVA Text conservatively.

    Guarantees:
    - output parses with parse_text when input parses;
    - idempotent for formatted output;
    - normalizes trailing whitespace and graph indentation.
    """
    # Validate first (do not format invalid syntax into misleading form)
    parse_text(source)
    lines = source.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    # drop final empty line from split; we'll add one
    if lines and lines[-1] == '':
        lines = lines[:-1]
    out = []
    in_graph = False
    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            out.append('')
            continue
        if stripped.startswith('#'):
            out.append(('  ' if in_graph else '') + stripped)
            continue
        if stripped.startswith('graph ') and stripped.endswith('{'):
            out.append(stripped)
            in_graph = True
            continue
        if stripped == '}' and in_graph:
            out.append('}')
            in_graph = False
            continue
        if in_graph:
            out.append('  ' + ' '.join(stripped.split()))
        else:
            out.append(' '.join(stripped.split()))
    formatted = '\n'.join(out).rstrip() + '\n'
    # Safety: formatter must preserve parseability and be stable
    parse_text(formatted)
    if format_text_once(formatted) != formatted:
        # Should not happen; keep deterministic
        return format_text_once(formatted)
    return formatted


def format_text_once(source: str) -> str:
    parse_text(source)
    lines = source.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if lines and lines[-1] == '':
        lines = lines[:-1]
    out = []
    in_graph = False
    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            out.append('')
            continue
        if stripped.startswith('#'):
            out.append(('  ' if in_graph else '') + stripped)
            continue
        if stripped.startswith('graph ') and stripped.endswith('{'):
            out.append(stripped)
            in_graph = True
            continue
        if stripped == '}' and in_graph:
            out.append('}')
            in_graph = False
            continue
        if in_graph:
            out.append('  ' + ' '.join(stripped.split()))
        else:
            out.append(' '.join(stripped.split()))
    return '\n'.join(out).rstrip() + '\n'
