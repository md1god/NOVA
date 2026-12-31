from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .core import execute_module, load_module, validate_module
from .errors import NovaError, ErrorCode, ErrorCategory

@dataclass(frozen=True)
class SandboxPolicy:
    allowed_capability_kinds: frozenset[str] = frozenset()
    allow_no_capabilities: bool = True

    def check_graph_capabilities(self, module: dict[str, Any], graph_name: str | None = None) -> None:
        graphs = {g['name']: g for g in module.get('graphs', [])}
        name = graph_name or module.get('graph') or (next(iter(graphs)) if len(graphs)==1 else None)
        if name not in graphs:
            raise NovaError(f'Unknown graph {name!r}.')
        caps = graphs[name].get('capabilities', {}) or {}
        if caps and not self.allow_no_capabilities and not self.allowed_capability_kinds:
            pass
        for cap_name, kind in caps.items():
            if kind not in self.allowed_capability_kinds:
                raise NovaError(
                    f'Sandbox denied capability {cap_name!r} kind {kind!r}',
                    code=ErrorCode.CAPABILITY_MISSING,
                    category=ErrorCategory.CAPABILITY,
                )


def run_sandboxed(module_or_path, *, graph_name=None, policy: SandboxPolicy | None = None, capabilities=None, inputs=None):
    policy = policy or SandboxPolicy()
    module = load_module(module_or_path) if not isinstance(module_or_path, dict) else module_or_path
    validate_module(module)
    policy.check_graph_capabilities(module, graph_name)
    return execute_module(module, graph_name=graph_name, capabilities=capabilities, inputs=inputs)
