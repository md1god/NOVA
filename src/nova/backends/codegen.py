from __future__ import annotations
from dataclasses import dataclass
from nova.native import compile_graph, NativeUnsupported

@dataclass(frozen=True)
class BackendCodegenResult:
    backend: str
    source: str
    graph: str
    source_map: dict | None = None

def emit_c_for_program(module: dict, *, graph: str | None = None) -> BackendCodegenResult:
    # Reuse existing native lowering as the C backend codegen slice.
    prog = compile_graph(module, graph_name=graph)
    return BackendCodegenResult(
        backend='c-reference', source=prog.source, graph=prog.graph,
        source_map=prog.source_map,
    )
