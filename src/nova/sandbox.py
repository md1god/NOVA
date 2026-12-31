from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from .core import execute_module, load_module, validate_module
from .errors import NovaError, ErrorCode, ErrorCategory
from .limits import Budgets, BudgetMeter

@dataclass(frozen=True)
class SandboxPolicy:
    allowed_capability_kinds: frozenset[str] = frozenset()
    allow_no_capabilities: bool = True
    budgets: Budgets = Budgets()

    def check_graph_capabilities(self, module: dict[str, Any], graph_name: str | None = None) -> str:
        graphs = {g['name']: g for g in module.get('graphs', [])}
        name = graph_name or module.get('graph') or (next(iter(graphs)) if len(graphs)==1 else None)
        if name not in graphs:
            raise NovaError(f'Unknown graph {name!r}.')
        caps = graphs[name].get('capabilities', {}) or {}
        for cap_name, kind in caps.items():
            if kind not in self.allowed_capability_kinds:
                raise NovaError(
                    f'Sandbox denied capability {cap_name!r} kind {kind!r}',
                    code=ErrorCode.CAPABILITY_MISSING,
                    category=ErrorCategory.CAPABILITY,
                )
        return name

    def enforce_budgets(self, module: dict[str, Any], graph_name: str) -> None:
        meter = BudgetMeter(self.budgets)
        graphs = {g['name']: g for g in module.get('graphs', [])}
        g = graphs[graph_name]
        # host-enforced pre-exec budget checks (conservative)
        meter.charge_cpu(len(g.get('nodes', [])))
        # rough static memory estimate: nodes + outputs
        meter.charge_memory((len(g.get('nodes', [])) + len(g.get('outputs', {}))) * 64)
        # deny file/network/device ops by budget unless explicitly allowed by policy kinds
        kinds = set((g.get('capabilities') or {}).values())
        if any(k.startswith('File.') for k in kinds):
            meter.charge_file(1)
        if any(k.startswith('Network.') for k in kinds):
            meter.charge_network(1)
        if any(k.startswith('Device.') or k.startswith('Audio.') for k in kinds):
            meter.charge_device(1)


def run_sandboxed(module_or_path, *, graph_name=None, policy: SandboxPolicy | None = None, capabilities=None, inputs=None):
    policy = policy or SandboxPolicy()
    module = load_module(module_or_path) if not isinstance(module_or_path, dict) else module_or_path
    validate_module(module)
    name = policy.check_graph_capabilities(module, graph_name)
    policy.enforce_budgets(module, name)
    return execute_module(module, graph_name=name, capabilities=capabilities, inputs=inputs)
