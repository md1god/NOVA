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


ALLOWED_DOM_CAPABILITIES = frozenset({"dom:read", "dom:write", "dom:events"})
_WASM_VALUE_TYPES = frozenset({"i32", "i64", "f32", "f64"})

ALLOWED_DOM_IMPORTS = (
    JsImport("nova_dom", "get_text", ("i32",), ("i32",), "dom:read"),
    JsImport("nova_dom", "set_text", ("i32", "i32"), (), "dom:write"),
    JsImport("nova_dom", "dispatch_event", ("i32", "i32"), ("i32",), "dom:events"),
)


def validate_import(imp: JsImport) -> None:
    if (
        not isinstance(imp.module, str) or not imp.module
        or not isinstance(imp.name, str) or not imp.name
    ):
        raise ValueError("module/name must be non-empty strings")
    if not isinstance(imp.capability, str) or imp.capability not in ALLOWED_DOM_CAPABILITIES:
        raise ValueError("DOM import capability is not allow-listed")
    if not isinstance(imp.params, tuple) or any(p not in _WASM_VALUE_TYPES for p in imp.params):
        raise ValueError("unsupported param type")
    if not isinstance(imp.results, tuple) or any(r not in _WASM_VALUE_TYPES for r in imp.results):
        raise ValueError("unsupported result type")
    if imp not in ALLOWED_DOM_IMPORTS:
        raise ValueError("DOM import signature is not allow-listed")


def allowed_imports() -> tuple[JsImport, ...]:
    for imp in ALLOWED_DOM_IMPORTS:
        validate_import(imp)
    return ALLOWED_DOM_IMPORTS
