"""Community package ecosystem index validation (U18-6)."""
from __future__ import annotations

from typing import Any

REQUIRED = {"name", "version", "repo", "license", "owner", "support"}


def validate_package_index(entries: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(entries, list):
        return ["index must be a list"]
    seen = set()
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            errors.append(f"entry[{i}] must be object")
            continue
        for k in sorted(REQUIRED):
            if k not in e or not isinstance(e[k], str) or not e[k].strip():
                errors.append(f"entry[{i}] missing:{k}")
        name = e.get("name")
        if isinstance(name, str):
            if name in seen:
                errors.append(f"duplicate:{name}")
            seen.add(name)
        if e.get("support") not in {"experimental", "supported", "deprecated", "unmaintained"}:
            errors.append(f"entry[{i}] bad support")
    return errors
