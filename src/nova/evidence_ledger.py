"""Machine-readable evidence ledger with proof/receipt separation (U11-6)."""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EvidenceEntry:
    id: str
    kind: str  # receipt|proof|report|artifact
    path: str
    sha256: str
    claim: str = ""
    notes: str = ""

    def validate(self) -> None:
        if not self.id or not self.kind or not self.path or len(self.sha256) != 64:
            raise ValueError("invalid evidence entry")
        if self.kind not in {"receipt", "proof", "report", "artifact"}:
            raise ValueError("invalid kind")


def build_ledger(entries: list[EvidenceEntry], *, name: str) -> dict[str, Any]:
    for e in entries:
        e.validate()
    by_kind = {}
    for e in entries:
        by_kind.setdefault(e.kind, 0)
        by_kind[e.kind] += 1
    return {
        "format": "nova.evidence-ledger/0.1",
        "name": name,
        "entries": [asdict(e) for e in entries],
        "summary": {"total": len(entries), "by_kind": by_kind},
        "separation": {
            "receipts": [e.id for e in entries if e.kind == "receipt"],
            "proofs": [e.id for e in entries if e.kind == "proof"],
        },
    }


def load_ledger(path: str | Path) -> dict[str, Any]:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if obj.get("format") != "nova.evidence-ledger/0.1":
        raise ValueError("unsupported ledger format")
    return obj
