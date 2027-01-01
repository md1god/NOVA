"""DOM/browser/JS boundary contract (U7-3).

Declarative boundary: NOVA WASM exports call into JS via explicit imported
functions; DOM access is capability-gated and never implicit.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JsImport:
    module: str
    name: str
    params: tuple[str, ...]
    results: tuple[str, ...]
    capability: str


ALLOWED_DOM_IMPORTS = (
    JsImport("nova_dom", "get_text", ("i32",), ("i32",), "dom:read"),
    JsImport("nova_dom", "set_text", ("i32", "i32"), (), "dom:write"),
    JsImport("nova_dom", "dispatch_event", ("i32", "i32"), ("i32",), "dom:events"),
)


def validate_import(imp: JsImport) -> None:
    if not imp.module or not imp.name:
        raise ValueError("module/name required")
    if not imp.capability.startswith("dom:"):
        raise ValueError("DOM imports require dom:* capability")
    if any(p not in {"i32", "i64", "f32", "f64"} for p in imp.params):
        raise ValueError("unsupported param type")


def allowed_imports() -> tuple[JsImport, ...]:
    for imp in ALLOWED_DOM_IMPORTS:
        validate_import(imp)
    return ALLOWED_DOM_IMPORTS
