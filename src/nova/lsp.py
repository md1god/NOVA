"""Minimal NOVA Text diagnostics/LSP-adjacent helper (U7-2 slice)."""
from __future__ import annotations

from typing import Any

from .text import parse_text


def diagnose_text(source: str, *, uri: str = '<memory>') -> dict[str, Any]:
    diags = []
    try:
        parse_text(source)
    except Exception as e:
        msg = str(e)
        line = 1
        col = 1
        # best-effort parse of "line N" / "Line N"
        import re
        m = re.search(r'[Ll]ine\s+(\d+)', msg)
        if m:
            line = int(m.group(1))
        diags.append({
            'range': {'start': {'line': max(line-1,0), 'character': max(col-1,0)}, 'end': {'line': max(line-1,0), 'character': max(col,0)}},
            'severity': 1,
            'message': msg,
            'source': 'nova',
        })
    return {'uri': uri, 'diagnostics': diags}
