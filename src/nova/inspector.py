"""Receipt/proof inspector and diagnostic explanations (U8-4)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .receipt import verify_receipt


def explain_receipt(obj: dict[str, Any]) -> dict[str, Any]:
    checks = []
    fmt = obj.get("format")
    checks.append({"name": "format", "ok": fmt in {"nova.receipt/0.1", "nova.receipt/0.2", "nova.receipt/0.3"}, "detail": fmt})
    errors = verify_receipt(obj)
    checks.append({"name": "verify_receipt", "ok": len(errors) == 0, "detail": errors[:5]})
    has_result = "result" in obj
    has_outputs = isinstance(obj.get("body"), dict) and (("outputs" in obj["body"]) ^ ("error" in obj["body"]))
    checks.append({"name": "has_result_or_outputs", "ok": has_result or has_outputs, "detail": list(obj.keys())[:10]})
    return {"kind": "receipt", "ok": all(c["ok"] for c in checks), "checks": checks}


def explain_proof(obj: dict[str, Any]) -> dict[str, Any]:
    checks = []
    fmt = obj.get("format")
    checks.append({"name": "format", "ok": fmt == "nova.proof/0.1", "detail": fmt})
    checks.append({"name": "has_claim", "ok": isinstance(obj.get("claim"), (str, dict)), "detail": type(obj.get("claim")).__name__})
    checks.append({"name": "has_evidence", "ok": "evidence" in obj, "detail": list(obj.keys())[:10]})
    return {"kind": "proof", "ok": all(c["ok"] for c in checks), "checks": checks}


def inspect_path(path: str | Path) -> dict[str, Any]:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, dict) and obj.get("format") == "nova.receipt/0.1":
        return explain_receipt(obj)
    if isinstance(obj, dict) and obj.get("format", "").startswith("nova.proof"):
        return explain_proof(obj)
    return {"kind": "unknown", "ok": False, "checks": [{"name": "format", "ok": False, "detail": obj.get("format") if isinstance(obj, dict) else type(obj).__name__}]}
