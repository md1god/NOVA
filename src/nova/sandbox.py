from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping

from .core import Capability, execute_module, load_module, validate_module
from .errors import NovaError, ErrorCode, ErrorCategory
from .limits import Budgets, BudgetMeter


@dataclass(frozen=True)
class SandboxPolicy:
    allowed_capability_kinds: frozenset[str] = frozenset()
    allow_no_capabilities: bool = True
    budgets: Budgets = Budgets()

    def _reachable_graphs(self, module: dict[str, Any], graph_name: str) -> list[str]:
        graphs = {graph.get("name"): graph for graph in module.get("graphs", [])}
        reachable: list[str] = []
        pending = deque([graph_name])
        while pending:
            current = pending.popleft()
            if current in reachable:
                continue
            graph = graphs.get(current)
            if graph is None:
                raise NovaError(f"Unknown graph {current!r}.")
            reachable.append(current)
            for node in graph.get("nodes", []):
                attrs = node.get("attributes", {})
                if isinstance(attrs, dict):
                    for key in ("then", "else", "body"):
                        child = attrs.get(key)
                        if isinstance(child, str) and child in graphs and child not in reachable:
                            pending.append(child)
        return reachable

    def check_graph_capabilities(
        self, module: dict[str, Any], graph_name: str | None = None
    ) -> str:
        graphs = {g["name"]: g for g in module.get("graphs", [])}
        name = graph_name or module.get("graph") or (
            next(iter(graphs)) if len(graphs) == 1 else None
        )
        if name not in graphs:
            raise NovaError(f"Unknown graph {name!r}.")
        required: dict[str, str] = {}
        for reachable in self._reachable_graphs(module, name):
            caps = graphs[reachable].get("capabilities", {}) or {}
            for cap_name, kind in caps.items():
                if not isinstance(cap_name, str) or not isinstance(kind, str):
                    raise NovaError(
                        "Sandbox capability declarations must map names to string kinds.",
                        code=ErrorCode.CAPABILITY_AUTHORITY,
                        category=ErrorCategory.CAPABILITY,
                    )
                if kind not in self.allowed_capability_kinds:
                    raise NovaError(
                        f"Sandbox denied capability {cap_name!r} kind {kind!r} in graph {reachable!r}",
                        code=ErrorCode.CAPABILITY_MISSING,
                        category=ErrorCategory.CAPABILITY,
                    )
                previous = required.setdefault(cap_name, kind)
                if previous != kind:
                    raise NovaError(
                        f"Sandbox capability {cap_name!r} is declared with conflicting kinds.",
                        code=ErrorCode.CAPABILITY_AUTHORITY,
                        category=ErrorCategory.CAPABILITY,
                    )
        if not required and not self.allow_no_capabilities:
            raise NovaError(
                "Sandbox policy requires at least one declared capability.",
                code=ErrorCode.CAPABILITY_MISSING,
                category=ErrorCategory.CAPABILITY,
            )
        return name

    def filter_capabilities(
        self, module: dict[str, Any], graph_name: str, capabilities: Mapping[str, Any] | None
    ) -> dict[str, Capability]:
        graphs = {g["name"]: g for g in module.get("graphs", [])}
        required: dict[str, str] = {}
        for reachable in self._reachable_graphs(module, graph_name):
            required.update(graphs[reachable].get("capabilities", {}) or {})
        filtered: dict[str, Capability] = {}
        for cap_name, grant in (capabilities or {}).items():
            expected = required.get(cap_name)
            actual = getattr(grant, "authority", None)
            if (
                expected is not None
                and expected in self.allowed_capability_kinds
                and actual == expected
                and isinstance(grant, Capability)
                and not grant.revoked
            ):
                filtered[cap_name] = grant
        return filtered

    def enforce_budgets(self) -> BudgetMeter:
        """Create the live host meter consumed by the interpreter execution loop."""
        return BudgetMeter(self.budgets)


def run_sandboxed(
    module_or_path,
    *,
    graph_name=None,
    policy: SandboxPolicy | None = None,
    capabilities=None,
    inputs=None,
):
    policy = policy or SandboxPolicy()
    module = load_module(module_or_path) if not isinstance(module_or_path, dict) else module_or_path
    validate_module(module)
    name = policy.check_graph_capabilities(module, graph_name)
    grants = policy.filter_capabilities(module, name, capabilities)
    meter = policy.enforce_budgets()
    return execute_module(
        module, graph_name=name, capabilities=grants, inputs=inputs, budget_meter=meter
    )
