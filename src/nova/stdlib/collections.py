from __future__ import annotations

from typing import Any


def stable_unique(items: list[Any]) -> list[Any]:
    if not isinstance(items, list):
        raise TypeError('list required')
    seen = set()
    out = []
    for item in items:
        try:
            key = ('h', item)
            hash(item)
        except Exception:
            # unhashable: linear scan
            if not any(item == x for x in out):
                out.append(item)
            continue
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out
