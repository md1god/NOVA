"""Validate independent review report artifacts (U16-6)."""
from __future__ import annotations

from typing import Any

REQUIRED = {"reviewer", "commit", "date", "scope", "findings", "independent"}
SEVERITIES = {"info", "low", "medium", "high", "critical"}


def validate_review_report(obj: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["report must be an object"]
    for k in sorted(REQUIRED):
        if k not in obj:
            errors.append(f"missing:{k}")
    if obj.get("independent") is not True:
        errors.append("independent must be true")
    findings = obj.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be a list")
    else:
        for i, f in enumerate(findings):
            if not isinstance(f, dict):
                errors.append(f"finding[{i}] must be object")
                continue
            for k in ["severity", "component", "description", "disposition"]:
                if k not in f:
                    errors.append(f"finding[{i}] missing:{k}")
            if f.get("severity") not in SEVERITIES:
                errors.append(f"finding[{i}] bad severity")
    return errors
