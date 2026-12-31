"""Hardware extension proposal descriptors (U17-2 research slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExtensionProposal:
    name: str
    ops: tuple[str, ...]
    optional: bool = True
    requires_fallback: bool = True
    basis: str = ""

    def validate(self) -> None:
        if not self.name.startswith("nova.ext."):
            raise ValueError("extension name must start with nova.ext.")
        if not self.ops:
            raise ValueError("ops required")
        if not self.optional:
            raise ValueError("extensions must be optional")
        if not self.requires_fallback:
            raise ValueError("fallback required")


def default_proposals() -> list[ExtensionProposal]:
    proposals = [
        ExtensionProposal("nova.ext.i32.checked_alu", ("core.i32.add.checked","core.i32.mul.checked","core.i32.rem.checked","core.i32.eq","core.i32.lt"), basis="U17-1 prevalence"),
        ExtensionProposal("nova.ext.i64.checked_alu", ("core.i64.add.checked","core.i64.mul.checked","core.i64.div.checked","core.i64.sub.checked"), basis="U17-1 prevalence"),
        ExtensionProposal("nova.ext.loop.step", ("core.loop.fold",), basis="U17-1 loop workloads"),
        ExtensionProposal("nova.ext.bool.reduce", ("core.bool.and","core.bool.or","core.bool.select"), basis="U17-1 prevalence"),
    ]
    for p in proposals:
        p.validate()
    return proposals
