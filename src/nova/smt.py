"""SMT-LIB2 export/provenance for selected NOVA contracts (U12-4)."""
from __future__ import annotations

import shutil, subprocess
from typing import Any


def contract_to_smt2_bool(name: str, left: str, op: str, right: str) -> str:
    ops = {"eq":"=", "lt":"<", "le":"<=", "gt":">", "ge":">="}
    if op not in ops:
        raise ValueError("unsupported op")
    return f"; contract {name}\n(assert (not ({ops[op]} {left} {right})))\n(check-sat)\n"


def solver_provenance() -> dict[str, Any]:
    prov = {"solvers": []}
    for name in ["z3", "cvc5"]:
        path = shutil.which(name)
        item: dict[str, Any] = {"name": name, "path": path}
        if path:
            try:
                p = subprocess.run([name, "--version"], capture_output=True, text=True, timeout=2)
                item["version"] = (p.stdout or p.stderr).strip().splitlines()[:1]
            except Exception as e:
                item["version_error"] = str(e)
        prov["solvers"].append(item)
    return prov
