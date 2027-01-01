"""Deterministic graph view model for NOVA Core modules (U8-3).

Pure data transformation: no execution, no filesystem side effects.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from .scheduler import schedule_graph


def _ref_parts(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str) or '.' not in value:
        return (None, None)
    node, port = value.split('.', 1)
    return (node, port)


def _node_source(node: Mapping[str, Any]) -> dict[str, Any] | None:
    src = node.get('source')
    if not isinstance(src, dict):
        return None
    out = {}
    for k in ('src', 'line', 'col', 'file', 'span'):
        if k in src:
            out[k] = src[k]
    return out or dict(src)


def build_source_machine_inspection(graph: Mapping[str, Any]) -> dict[str, Any]:
    """Map source-level nodes to machine execution plan (source-to-machine inspection)."""
    name = graph.get('name') or '<graph>'
    nodes = graph.get('nodes', [])
    plan = schedule_graph(name, nodes)
    by_id = {n.get('id'): n for n in nodes if isinstance(n, dict)}
    wave_index: dict[str, int] = {}
    for wi, wave in enumerate(plan.get('waves', [])):
        for nid in wave:
            wave_index[nid] = wi
    steps = []
    for i, nid in enumerate(plan.get('order', []), 1):
        n = by_id.get(nid, {})
        inputs = n.get('inputs', {}) if isinstance(n.get('inputs'), dict) else {}
        outputs = n.get('outputs', {}) if isinstance(n.get('outputs'), dict) else {}
        steps.append({
            'step': i,
            'wave': wave_index.get(nid),
            'source_node': nid,
            'op': n.get('op'),
            'source': _node_source(n) if isinstance(n, Mapping) else None,
            'reads': inputs,
            'writes': outputs,
            'deps': list(plan.get('dependencies', {}).get(nid, [])),
        })
    return {
        'format': 'nova.source-machine-inspection/0.1',
        'graph': plan['graph'],
        'order': plan['order'],
        'waves': plan['waves'],
        'effects': plan.get('effects', []),
        'steps': steps,
    }


def build_source_to_c_inspection(module: Mapping[str, Any], graph_name: str | None = None) -> dict[str, Any]:
    """Map source graph nodes to generated C backend output (source-to-machine inspection)."""
    from . import core
    from .native import compile_graph

    graphs = {g.get('name'): g for g in module.get('graphs', []) if isinstance(g, dict)}
    selected = core.default_graph_name(list(graphs)) if graph_name is None else graph_name
    if selected not in graphs:
        raise ValueError(f"unknown graph: {selected}")
    graph = graphs[selected]
    prog = compile_graph(dict(module), graph_name=selected)
    c_source = prog.source
    c_lines = c_source.splitlines()

    # Same mapping as native.compile_graph: ordered by validated schedule, local name n{index}.
    orders = core.validate_module(dict(module))
    nodes = {node['id']: node for node in graph.get('nodes', []) if isinstance(node, dict)}
    ordered = [nodes[node_id] for node_id in orders[selected]]
    local = {node['id']: f"n{index}" for index, node in enumerate(ordered)}

    mappings = []
    for index, node in enumerate(ordered):
        nid = node['id']
        symbol = local[nid]
        # lines where the C symbol is assigned/declared/used or node id appears in diagnostics
        line_refs = []
        snippets = []
        for ln, text in enumerate(c_lines, 1):
            if re.search(rf"\b{symbol}\b", text) or any(
                re.search(re.escape(marker) + r"(?![\w-])", text)
                for marker in (f"Node {nid}", f"precondition failed: {nid}",
                               f"invalid bool input {nid}", f"invalid i32 input {nid}")
            ):
                line_refs.append(ln)
                if len(snippets) < 4:
                    snippets.append(text.strip())
        mappings.append({
            'source_node': nid,
            'op': node.get('op'),
            'source': _node_source(node),
            'c_symbol': symbol,
            'c_line_numbers': line_refs,
            'c_snippets': snippets,
        })
    return {
        'format': 'nova.source-to-c-inspection/0.1',
        'graph': selected,
        'backend': 'c-reference',
        'c_source': c_source,
        'mappings': mappings,
    }


def build_graph_view(graph: Mapping[str, Any]) -> dict[str, Any]:
    name = graph.get('name') or '<graph>'
    nodes = graph.get('nodes', [])
    plan = schedule_graph(name, nodes)
    node_rows = []
    edges = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = n.get('id')
        inputs = n.get('inputs', {}) if isinstance(n.get('inputs'), dict) else {}
        for port, ref in inputs.items():
            src, src_port = _ref_parts(ref)
            if src is not None:
                edges.append({'from': src, 'from_port': src_port, 'to': nid, 'to_port': port, 'kind': 'data'})
        node_rows.append({
            'id': nid,
            'op': n.get('op'),
            'inputs': inputs,
            'outputs': n.get('outputs', {}),
            'args': n.get('args', {}),
            'source': _node_source(n),
        })
    # stable edge order
    edges.sort(key=lambda e: (str(e['to']), str(e['to_port']), str(e['from']), str(e['from_port'])))
    inspection = build_source_machine_inspection(graph)
    return {
        'format': 'nova.graph-view/0.1',
        'name': plan['graph'],
        'order': plan['order'],
        'waves': plan['waves'],
        'nodes': node_rows,
        'edges': edges,
        'effects': plan.get('effects', []),
        'inspection': inspection,
    }


def build_module_view(module: Mapping[str, Any]) -> dict[str, Any]:
    graphs = module.get('graphs', [])
    return {
        'format': 'nova.module-graph-view/0.1',
        'module': module.get('module'),
        'graphs': [build_graph_view(g) for g in graphs if isinstance(g, Mapping)],
    }