"""Experimental WebAssembly backend with an explicitly bounded Core Graph subset.

Lowers validated NOVA graphs to a ``.wasm`` binary using a hand-written encoder and runs them in Node.
Supported scalar values are ``bool``, ``i32``, ``i64``, and ``u64``. A deliberately narrow array ABI
supports one ``f64[]`` input, one row-major ``core.f64m.transpose``, and one ``f64[]`` output using
host-planned wasm32 linear memory. It enforces positive dimensions, exact shape, array/work limits,
finite little-endian binary64 payloads, and a 64-MiB aggregate batch-memory budget. Rectangular parity
is tested against the reference interpreter. Matrix multiplication, scalar floating-point operations,
general array operations, and additional array graph shapes remain unsupported and fail closed.

Supported scalar operations include matching integer and boolean operations, casts, constants, inputs,
graph outputs, contracts, and bounded ``core.loop.fold``. Pure ``core.region.if`` branches are lowered
lazily when both branches use only supported scalar types, have the validated explicit signature, and
obey the 16-level nesting and acyclic-reference limits. Only the selected branch executes.

Capabilities, effects, tracing, loops inside conditional regions, and other unsupported features fail
closed with ``WasmUnsupported`` at compile time. Runtime errors are returned as status codes tied to
source sites so Python can report the reference interpreter's error message.
This backend is not a sandbox: Node runs the module without isolation added here.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Any, Mapping

from . import core, loops, numeric, regions, wasm_memory
from .core import Capability, Limits, NovaError
from .errors import ErrorCategory, ErrorCode

SUPPORTED_TYPES = {"bool", "i32", "i64", "u64", "f64[]"}
# Keep scalar floating point/statistics excluded; the first array ABI slice supports transpose only.
SUPPORTED_OPS = (set(core.OPS) - set(numeric.NUM_OPS) - {"core.i32.trace"})
SUPPORTED_OPS.add("core.f64m.transpose")
SUPPORTED_OPS -= {op for op in SUPPORTED_OPS if op.startswith("core.str.")}
SUPPORTED_OPS -= {op for op in SUPPORTED_OPS if op.startswith("core.bytes.")}
SUPPORTED_OPS -= {op for op in SUPPORTED_OPS if op.startswith("core.text.")}
I64_MIN, I64_MAX = -(2**63), 2**63 - 1
U64_MAX = 2**64 - 1
I32_MIN, I32_MAX = -(2**31), 2**31 - 1
MAX_BATCH_JOBS = 1024
MAX_BATCH_WASM_BYTES = 16 * 1024 * 1024
MAX_BATCH_LINEAR_MEMORY_BYTES = wasm_memory.MAX_LINEAR_MEMORY_BYTES
MAX_BATCH_VALUES = 250_000


class WasmUnsupported(NovaError):
    """The graph uses a feature outside the wasm backend's subset."""
    unsupported_by_backend = True  # lets the conformance runner report a skip, never a pass


def _unsupported(what: str) -> WasmUnsupported:
    return WasmUnsupported(f"unsupported by the wasm backend: {what}.")


def _worst_case_region_work(graphs: Mapping[str, dict[str, Any]], entry: str) -> int:
    """Conservative upper bound of selected-region node visits for one run.

    Each conditional executes exactly one branch, so use the more expensive branch.
    A bounded loop can execute its body max_iters times and one final time to observe
    termination, so multiply its body-region cost by max_iters + 1.
    """
    cache: dict[str, int] = {}
    visiting: set[str] = set()

    def graph_cost(name: str) -> int:
        if name in cache:
            return cache[name]
        if name in visiting:
            raise _unsupported(f"recursive graph reference while estimating region work at {name}")
        visiting.add(name)
        graph = graphs[name]
        total = 0
        for node in graph["nodes"]:
            op = node["op"]
            if op == regions.IF_OP:
                attrs = node["attributes"]
                branch_cost = max(
                    len(graphs[attrs[key]]["nodes"]) + graph_cost(attrs[key])
                    for key in ("then", "else")
                )
                total += branch_cost
            elif op == loops.LOOP_OP:
                attrs = node["attributes"]
                total += (attrs["max_iters"] + 1) * graph_cost(attrs["body"])
        visiting.remove(name)
        cache[name] = total
        return total

    return graph_cost(entry)


# ------------------------------------------------------------------ binary encoder ---------------

def _uleb(n: int) -> bytes:
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise NovaError(f"uleb128 expects a non-negative integer, got {n!r}")
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _sleb(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if (n == 0 and not b & 0x40) or (n == -1 and b & 0x40):
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def _vec(items: list[bytes]) -> bytes:
    return _uleb(len(items)) + b"".join(items)


def _section(section_id: int, payload: bytes) -> bytes:
    return bytes([section_id]) + _uleb(len(payload)) + payload


def _name(text: str) -> bytes:
    raw = text.encode("utf-8")
    return _uleb(len(raw)) + raw


VT = {"bool": 0x7F, "i32": 0x7F, "i64": 0x7E, "u64": 0x7E}
I32, I64 = 0x7F, 0x7E

# opcodes
OP = dict(block=0x02, loop=0x03, if_=0x04, else_=0x05, end=0x0B, br=0x0C, ret=0x0F, call=0x10, select=0x1B,
          lget=0x20, lset=0x21, ltee=0x22, gset=0x24, i32c=0x41, i64c=0x42,
          i32_eqz=0x45, i32_eq=0x46, i32_ne=0x47, i32_lt=0x48, i32_gt=0x4A, i32_le=0x4C, i32_ge=0x4E,
          i64_eqz=0x50, i64_eq=0x51, i64_ne=0x52, i64_lt=0x53, i64_lt_u=0x54, i64_gt=0x55, i64_gt_u=0x56, i64_le=0x57, i64_le_u=0x58, i64_ge=0x59, i64_ge_u=0x5A,
          i32_add=0x6A, i32_sub=0x6B, i32_mul=0x6C, i32_div=0x6D, i32_rem=0x6F, i32_and=0x71, i32_or=0x72,
          i32_xor=0x73, i32_wrap=0xA7, i32_ge_u=0x4F, i32_div_u=0x6E, i32_rem_u=0x70,
           f64_load=0x2B, f64_store=0x39,
          i64_add=0x7C, i64_sub=0x7D, i64_mul=0x7E, i64_div=0x7F, i64_div_u=0x80, i64_rem=0x81, i64_rem_u=0x82, i64_xor=0x85, i64_ext=0xAC)
EMPTY = 0x40


class _Code:
    """Instruction buffer for one function with typed locals."""

    def __init__(self, params: list[int], results: list[int]):
        self.params, self.results = params, results
        self.locals: list[int] = []
        self.b = bytearray()

    def local(self, vt: int) -> int:
        self.locals.append(vt)
        return len(self.params) + len(self.locals) - 1

    def op(self, name: str, *imm: bytes) -> None:
        self.b.append(OP[name])
        for chunk in imm:
            self.b += chunk

    def get(self, idx: int) -> None: self.op("lget", _uleb(idx))
    def set(self, idx: int) -> None: self.op("lset", _uleb(idx))
    def tee(self, idx: int) -> None: self.op("ltee", _uleb(idx))
    def c32(self, v: int) -> None: self.op("i32c", _sleb(v))
    def c64(self, v: int) -> None: self.op("i64c", _sleb(v))
    def end(self) -> None: self.op("end")

    def if_(self) -> None:
        self.op("if_", bytes([EMPTY]))

    def if_type(self, type_index: int) -> None:
        """Start an if/else block using a multi-value block type from the type section."""
        self.op("if_", _sleb(type_index))

    def propagate_status(self, status_local: int) -> None:
        """Return a nested helper's status with zero padding for the enclosing function."""
        self.get(status_local)
        for vt in self.results[1:]:
            self.c32(0) if vt == I32 else self.c64(0)
        self.op("ret")

    def fail(self, site: int) -> None:
        """Return status ``site + 1`` (non-zero) with zero padding for the remaining results."""
        self.c32(site + 1)
        for vt in self.results[1:]:
            self.c32(0) if vt == I32 else self.c64(0)
        self.op("ret")

    def body(self) -> bytes:
        groups: list[bytes] = []
        for vt in self.locals:  # one entry per local keeps the encoder trivial
            groups.append(_uleb(1) + bytes([vt]))
        return _vec(groups) + bytes(self.b) + bytes([OP["end"]])


# ------------------------------------------------------------------ lowering ---------------------

@dataclass
class WasmProgram:
    """A compiled entry graph: the binary plus what is needed to call it and map its results."""
    wasm: bytes
    graph: str
    params: list[tuple[str, str]]           # input name, type (in call order)
    outputs: list[tuple[str, str]]          # output name, type (exported globals out0, out1, ...)
    sites: list[dict[str, str]] = field(default_factory=list)  # status code - 1 -> structured error (message/code/category)
    memory_plan: wasm_memory.LinearMemoryPlan | None = field(default=None, repr=False)


class _Lowering:
    def __init__(self, module: dict[str, Any], orders: dict[str, list[str]], entry: str,
                 limits: Limits | None = None,
                 memory_plan: wasm_memory.LinearMemoryPlan | None = None):
        self.module, self.orders, self.entry = module, orders, entry
        self.limits = limits or core.DEFAULT_LIMITS
        self.memory_plan = memory_plan
        self.graphs = {g["name"]: g for g in module["graphs"]}
        self.sites: list[str] = []
        self.types: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
        self.funcs: list[tuple[int, _Code]] = []   # (type index, code); index 0 reserved for entry
        self.body_index: dict[str, int] = {}
        self.region_index: dict[str, int] = {}
        self.checked_graphs: set[tuple[str, bool]] = set()
        self.checking_graphs: set[tuple[str, bool]] = set()

    def site(self, message: str, *, code: str = ErrorCode.VALIDATION_ERROR, category: str = ErrorCategory.VALIDATION) -> int:
        self.sites.append({"message": message, "code": code, "category": category})
        return len(self.sites) - 1

    def type_index(self, params: list[int], results: list[int]) -> int:
        sig = (tuple(params), tuple(results))
        if sig not in self.types:
            self.types.append(sig)
        return self.types.index(sig)

    # -- graph checks -------------------------------------------------------------------------
    def check_graph(self, graph: dict[str, Any], is_entry: bool) -> None:
        name = graph["name"]
        key = (name, is_entry)
        if key in self.checked_graphs:
            return
        if key in self.checking_graphs:
            raise _unsupported(f"recursive control-flow graph reference at {name}")
        self.checking_graphs.add(key)
        try:
            if graph.get("capabilities"):
                raise _unsupported(f"graph {name} declares capabilities")
            if graph.get("adjusted_only"):
                raise _unsupported(f"graph {name} uses adjusted_only")
            for node in graph["nodes"]:
                op, nid = node["op"], node["id"]
                if op in ("core.const", "core.input", loops.LOOP_OP, regions.IF_OP):
                    pass
                elif op not in SUPPORTED_OPS:
                    raise _unsupported(f"operation {op} (node {nid})")
                value_type = node["outputs"]["value"]
                if value_type not in SUPPORTED_TYPES:
                    raise _unsupported(f"type {value_type} (node {nid})")
                if value_type == "f64[]" and (
                    not is_entry or op not in {"core.input", "core.f64m.transpose"}
                ):
                    raise _unsupported(f"array value on node {nid} outside entry transpose path")
                if op == "core.const" and value_type == "f64[]":
                    raise _unsupported("f64[] constants")
                if op == "core.f64m.transpose" and not is_entry:
                    raise _unsupported("matrix transpose inside a nested region")
                if op == loops.LOOP_OP:
                    if not is_entry:
                        raise _unsupported("loops outside the entry graph")
                    self.check_graph(self.graphs[node["attributes"]["body"]], False)
                elif op == regions.IF_OP:
                    attrs = node["attributes"]
                    self.check_graph(self.graphs[attrs["then"]], False)
                    self.check_graph(self.graphs[attrs["else"]], False)
            self.checked_graphs.add(key)
        finally:
            self.checking_graphs.discard(key)

    # -- function emission --------------------------------------------------------------------
    def emit_nodes(self, graph: dict[str, Any], c: _Code, local_of: dict[str, int],
                   is_entry: bool, array_length_of: dict[str, int] | None = None) -> None:
        nodes = {n["id"]: n for n in graph["nodes"]}
        required = set(graph.get("requires", []))
        gname = graph["name"]
        array_length_of = {} if array_length_of is None else array_length_of
        for nid in self.orders[gname]:
            node = nodes[nid]
            op, vt = node["op"], node["outputs"]["value"]
            where = f"Node {nid}"
            if op == "core.input":
                dst = local_of[nid]
            else:
                dst = local_of[nid] = c.local(I32 if vt == "f64[]" else VT[vt])
                if vt == "f64[]":
                    array_length_of[nid] = c.local(I32)
            if op == "core.input":
                pass
            elif op == "core.const":
                v = node["attributes"]["value"]
                if vt == "bool":
                    c.c32(1 if v else 0)
                elif vt == "i32":
                    c.c32(v)
                elif vt == "u64":
                    c.c64(v if v <= I64_MAX else v - (1 << 64))
                else:
                    c.c64(v)
                c.set(dst)
            elif op == loops.LOOP_OP:
                self.emit_loop(node, c, local_of, dst, where)
            elif op == regions.IF_OP:
                self.emit_if(node, c, local_of, dst, where)
            elif op == "core.f64m.transpose":
                self.emit_matrix_transpose(node, c, local_of, array_length_of, dst, array_length_of[nid], where)
            else:
                args = [local_of[core._split_ref(node["inputs"][k], nid)[0]] for k in core.OPS[op][0]]
                self.emit_op(op, c, args, dst, where)
            if nid in required:
                c.get(dst)
                c.op("i32_eqz")
                c.if_()
                c.fail(self.site(f"Graph {gname}: precondition failed: {nid}.", code=ErrorCode.PRECONDITION_FAILED, category=ErrorCategory.EXECUTION))
                c.end()

    def emit_matrix_transpose(
        self,
        node: dict[str, Any],
        c: _Code,
        local_of: dict[str, int],
        array_length_of: dict[str, int],
        dst: int,
        dst_length: int,
        where: str,
    ) -> None:
        """Lower one bounded row-major f64[] transpose to checked wasm32 linear memory."""
        if self.memory_plan is None:
            raise _unsupported("matrix transpose without a host memory plan")
        inputs = node["inputs"]
        matrix_id = core._split_ref(inputs["matrix"], node["id"])[0]
        rows_id = core._split_ref(inputs["rows"], node["id"])[0]
        columns_id = core._split_ref(inputs["columns"], node["id"])[0]
        output_name = next(
            (name for name, ref in self.graphs[self.entry].get("outputs", {}).items()
             if core._split_ref(ref, name)[0] == node["id"]),
            None,
        )
        if output_name is None:
            raise _unsupported("matrix transpose result must be a graph output")
        output_pointer = self.memory_plan.output_span(output_name).pointer
        max_cells = min(self.limits.max_array_length, self.limits.max_matrix_work)

        invalid_dimensions = self.site(f"{where}: matrix dimensions must be positive i32 integers.")
        for dimension in (rows_id, columns_id):
            c.get(local_of[dimension]); c.c32(0); c.op("i32_le"); c.if_()
            c.fail(invalid_dimensions); c.end()

        cells64 = c.local(I64)
        cells = c.local(I32)
        c.get(local_of[rows_id]); c.op("i64_ext")
        c.get(local_of[columns_id]); c.op("i64_ext")
        c.op("i64_mul"); c.set(cells64)
        too_large = self.site(
            f"{where}: transpose exceeds the configured array or matrix-work limit.",
            code=ErrorCode.LIMIT_EXCEEDED, category=ErrorCategory.RESOURCE,
        )
        c.get(cells64); c.c64(max_cells); c.op("i64_gt_u"); c.if_()
        c.fail(too_large); c.end()
        c.get(cells64); c.op("i32_wrap"); c.set(cells)

        mismatch = self.site(f"{where}: matrix element count does not equal rows x columns.")
        c.get(array_length_of[matrix_id]); c.get(cells); c.op("i32_ne"); c.if_()
        c.fail(mismatch); c.end()

        c.c32(output_pointer); c.set(dst)
        c.get(cells); c.set(dst_length)

        index = c.local(I32)
        row = c.local(I32)
        column = c.local(I32)
        output_index = c.local(I32)
        value = c.local(0x7C)
        c.c32(0); c.set(index)
        c.op("block", bytes([EMPTY]))
        c.op("loop", bytes([EMPTY]))
        c.get(index); c.get(cells); c.op("i32_ge_u")
        c.if_(); c.op("br", _uleb(2)); c.end()
        c.get(index); c.get(local_of[columns_id]); c.op("i32_div_u"); c.set(row)
        c.get(index); c.get(local_of[columns_id]); c.op("i32_rem_u"); c.set(column)
        c.get(column); c.get(local_of[rows_id]); c.op("i32_mul")
        c.get(row); c.op("i32_add"); c.set(output_index)
        c.get(local_of[matrix_id]); c.get(index); c.c32(8); c.op("i32_mul"); c.op("i32_add")
        c.op("f64_load", _uleb(3), _uleb(0)); c.set(value)
        c.get(dst); c.get(output_index); c.c32(8); c.op("i32_mul"); c.op("i32_add")
        c.get(value); c.op("f64_store", _uleb(3), _uleb(0))
        c.get(index); c.c32(1); c.op("i32_add"); c.set(index)
        c.op("br", _uleb(0))
        c.end()
        c.end()

    def emit_op(self, op: str, c: _Code, a: list[int], dst: int, where: str) -> None:
        overflow = lambda: self.site(f"{where}: checked arithmetic overflow.", code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)  # noqa: E731
        divzero = lambda: self.site(f"{where}: division by zero.", code=ErrorCode.DIVIDE_BY_ZERO, category=ErrorCategory.EXECUTION)  # noqa: E731
        parts = op.split(".")
        if op == "core.bool.select":
            c.get(a[1]); c.get(a[2]); c.get(a[0]); c.op("select"); c.set(dst)
        elif op in ("core.bool.and", "core.bool.or"):
            c.get(a[0]); c.get(a[1]); c.op("i32_and" if op.endswith("and") else "i32_or"); c.set(dst)
        elif op == "core.bool.not":
            c.get(a[0]); c.op("i32_eqz"); c.set(dst)
        elif op == "core.i32.to_i64":
            c.get(a[0]); c.op("i64_ext"); c.set(dst)
        elif op == "core.i64.to_i32.checked":
            # fits iff extend(wrap(v)) == v
            c.get(a[0]); c.op("i32_wrap"); c.op("i64_ext"); c.get(a[0]); c.op("i64_ne")
            c.if_(); c.fail(self.site(f"{where}: value does not fit in i32.", code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)); c.end()
            c.get(a[0]); c.op("i32_wrap"); c.set(dst)
        elif op == "core.i64.to_u64.checked":
            c.get(a[0]); c.c64(0); c.op("i64_lt")
            c.if_(); c.fail(self.site(f"{where}: value does not fit in u64.", code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)); c.end()
            c.get(a[0]); c.set(dst)
        elif op == "core.u64.to_i64.checked":
            c.get(a[0]); c.c64(I64_MAX); c.op("i64_gt_u")
            c.if_(); c.fail(self.site(f"{where}: value does not fit in i64.", code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)); c.end()
            c.get(a[0]); c.set(dst)
        elif parts[1] == "u64":
            kind = parts[2]
            if kind in ("eq", "ne", "lt", "le", "gt", "ge"):
                c.get(a[0]); c.get(a[1])
                c.op(f"i64_{kind}" if kind in ("eq", "ne") else f"i64_{kind}_u")
                c.set(dst)
            elif kind in ("div", "rem"):
                c.get(a[1]); c.op("i64_eqz")
                c.if_(); c.fail(divzero()); c.end()
                c.get(a[0]); c.get(a[1]); c.op("i64_div_u" if kind == "div" else "i64_rem_u"); c.set(dst)
            elif kind in ("add", "sub", "mul"):
                c.get(a[0]); c.get(a[1]); c.op(f"i64_{kind}"); c.set(dst)
                if kind == "add":
                    c.get(dst); c.get(a[0]); c.op("i64_lt_u")
                    c.if_(); c.fail(overflow()); c.end()
                elif kind == "sub":
                    c.get(a[0]); c.get(a[1]); c.op("i64_lt_u")
                    c.if_(); c.fail(overflow()); c.end()
                else:
                    c.get(a[1]); c.op("i64_eqz"); c.op("i32_eqz")
                    c.if_()
                    c.get(dst); c.get(a[1]); c.op("i64_div_u"); c.get(a[0]); c.op("i64_ne")
                    c.if_(); c.fail(overflow()); c.end()
                    c.end()
            else:
                raise _unsupported(f"operation {op}")
        elif parts[1] in ("i32", "i64"):
            ty, kind = parts[1], parts[2]
            if kind in ("eq", "ne", "lt", "le", "gt", "ge"):
                c.get(a[0]); c.get(a[1]); c.op(f"{ty}_{kind}"); c.set(dst)
            elif ty == "i32" and parts[-1] == "wrapping":
                c.get(a[0]); c.get(a[1]); c.op(f"i32_{kind}"); c.set(dst)
            elif kind in ("div", "rem"):
                zero_op = "i32_eqz" if ty == "i32" else "i64_eqz"
                c.get(a[1]); c.op(zero_op); c.if_(); c.fail(divzero()); c.end()
                if kind == "div":  # MIN / -1 would trap in wasm and overflow in NOVA
                    c.get(a[1]); (c.c32 if ty == "i32" else c.c64)(-1); c.op(f"{ty}_eq")
                    c.get(a[0]); (c.c32 if ty == "i32" else c.c64)(I32_MIN if ty == "i32" else I64_MIN)
                    c.op(f"{ty}_eq"); c.op("i32_and")
                    c.if_(); c.fail(overflow()); c.end()
                c.get(a[0]); c.get(a[1]); c.op(f"{ty}_{kind}"); c.set(dst)
            elif ty == "i32":  # add/sub/mul checked: compute in i64 and range-check
                c.get(a[0]); c.op("i64_ext"); c.get(a[1]); c.op("i64_ext"); c.op(f"i64_{kind}")
                r = c.local(I64)
                c.tee(r); c.op("i32_wrap"); c.op("i64_ext"); c.get(r); c.op("i64_ne")
                c.if_(); c.fail(overflow()); c.end()
                c.get(r); c.op("i32_wrap"); c.set(dst)
            else:  # i64 add/sub/mul checked
                c.get(a[0]); c.get(a[1]); c.op(f"i64_{kind}"); c.set(dst)
                if kind == "add":    # overflow iff sign(a)==sign(b)!=sign(r): (a^r)&(b^r) < 0
                    c.get(a[0]); c.get(dst); c.op("i64_xor"); c.get(a[1]); c.get(dst); c.op("i64_xor")
                    self._i64_and(c)
                elif kind == "sub":  # overflow iff (a^b)&(a^r) < 0
                    c.get(a[0]); c.get(a[1]); c.op("i64_xor"); c.get(a[0]); c.get(dst); c.op("i64_xor")
                    self._i64_and(c)
                if kind in ("add", "sub"):
                    c.c64(0); c.op("i64_lt"); c.if_(); c.fail(overflow()); c.end()
                else:  # mul: (a == -1 && b == MIN) || (a != 0 && a != -1 && r / a != b)
                    c.get(a[0]); c.c64(-1); c.op("i64_eq"); c.get(a[1]); c.c64(I64_MIN); c.op("i64_eq"); c.op("i32_and")
                    c.if_(); c.fail(overflow()); c.end()
                    c.get(a[0]); c.c64(-1); c.op("i64_ne"); c.get(a[0]); c.op("i64_eqz"); c.op("i32_eqz"); c.op("i32_and")
                    c.if_()
                    c.get(dst); c.get(a[0]); c.op("i64_div"); c.get(a[1]); c.op("i64_ne")
                    c.if_(); c.fail(overflow()); c.end()
                    c.end()
        else:  # pragma: no cover - check_graph rejects everything else
            raise _unsupported(f"operation {op}")

    @staticmethod
    def _i64_and(c: _Code) -> None:
        c.b.append(0x83)  # i64.and

    def region_function(self, graph_name: str, names: list[str]) -> int:
        """Compile a pure scalar region to a helper returning (status, value)."""
        if graph_name in self.region_index:
            return self.region_index[graph_name]
        graph = self.graphs[graph_name]
        input_types = {
            node["id"]: node["outputs"]["value"]
            for node in graph["nodes"] if node["op"] == "core.input"
        }
        params = [VT[input_types[name]] for name in names]
        producer = core._split_ref(graph["outputs"]["value"], graph_name)[0]
        output_types = {node["id"]: node["outputs"]["value"] for node in graph["nodes"]}
        result_vt = VT[output_types[producer]]
        code = _Code(params, [I32, result_vt])

        # Reserve the function index before emitting nested regions. This keeps
        # every call index stable when a branch itself contains another branch.
        index = len(self.funcs)
        self.region_index[graph_name] = index
        self.funcs.append((self.type_index(params, [I32, result_vt]), code))
        local_of = {name: pos for pos, name in enumerate(names)}
        self.emit_nodes(graph, code, local_of, False)
        code.c32(0)
        code.get(local_of[producer])
        return index

    def emit_if(self, node: dict[str, Any], c: _Code, local_of: dict[str, int],
                dst: int, where: str) -> None:
        """Lower lazy branches to a WebAssembly multi-value if selecting one helper call."""
        attrs = node["attributes"]
        names = sorted(key for key in node["inputs"] if key != "condition")
        then_function = self.region_function(attrs["then"], names)
        else_function = self.region_function(attrs["else"], names)
        result_vt = VT[node["outputs"]["value"]]
        result_signature = self.type_index([], [I32, result_vt])

        condition = core._split_ref(node["inputs"]["condition"], node["id"])[0]
        c.get(local_of[condition])
        c.if_type(result_signature)
        for name in names:
            producer = core._split_ref(node["inputs"][name], node["id"])[0]
            c.get(local_of[producer])
        c.op("call", _uleb(then_function))
        c.op("else_")
        for name in names:
            producer = core._split_ref(node["inputs"][name], node["id"])[0]
            c.get(local_of[producer])
        c.op("call", _uleb(else_function))
        c.end()

        # The if expression leaves [status, value] on the stack.
        status_local = c.local(I32)
        result_local = c.local(result_vt)
        c.set(result_local)
        c.set(status_local)
        c.get(status_local)
        c.if_()
        c.propagate_status(status_local)
        c.end()
        c.get(result_local)
        c.set(dst)

    def emit_loop(self, node: dict[str, Any], c: _Code, local_of: dict[str, int], dst: int, where: str) -> None:
        attrs = node["attributes"]
        names = sorted(node["inputs"])
        body_fn = self.body_function(attrs["body"], names)
        types = {n["id"]: n["outputs"]["value"] for n in self.graphs[attrs["body"]]["nodes"]}
        state = {}
        for key in names:
            st = c.local(VT[types[key]])
            c.get(local_of[core._split_ref(node["inputs"][key], node["id"])[0]]); c.set(st)
            state[key] = st
        nxt = {key: c.local(VT[types[key]]) for key in names}
        cont, status, counter = c.local(I32), c.local(I32), c.local(I32)
        c.c32(0); c.set(counter)
        limit = self.site(
            f"{where}: iteration limit of {attrs['max_iters']} reached while the loop still continues.",
            code=ErrorCode.ITERATION_LIMIT_EXCEEDED,
            category=ErrorCategory.RESOURCE,
        )
        c.op("block", bytes([EMPTY]))
        c.op("loop", bytes([EMPTY]))
        for key in names:
            c.get(state[key])
        c.op("call", _uleb(body_fn))
        for key in reversed(names):
            c.set(nxt[key])
        c.set(cont); c.set(status)
        c.get(status); c.if_(); c.get(status); c.op("ret"); c.end()
        c.get(cont); c.op("i32_eqz"); c.if_()
        c.get(state[attrs["result"]]); c.set(dst); c.op("br", _uleb(2))
        c.end()
        c.get(counter); c.c32(attrs["max_iters"]); c.op("i32_eq"); c.if_(); c.fail(limit); c.end()
        c.get(counter); c.c32(1); c.op("i32_add"); c.set(counter)
        for key in names:
            c.get(nxt[key]); c.set(state[key])
        c.op("br", _uleb(0))
        c.end()  # loop
        c.end()  # block

    def body_function(self, body_name: str, names: list[str]) -> int:
        if body_name in self.body_index:
            return self.body_index[body_name]
        graph = self.graphs[body_name]
        types = {n["id"]: n["outputs"]["value"] for n in graph["nodes"]}
        params = [VT[types[k]] for k in names]
        results = [I32, I32] + [VT[types[k]] for k in names]
        c = _Code(params, results)
        local_of = {k: i for i, k in enumerate(names)}
        self.emit_nodes(graph, c, local_of, False)
        c.c32(0)
        c.get(local_of[core._split_ref(graph["outputs"]["continue"], body_name)[0]])
        for k in names:
            if f"next_{k}" in graph["outputs"]:
                c.get(local_of[core._split_ref(graph["outputs"][f"next_{k}"], body_name)[0]])
            else:
                c.get(local_of[k])  # omitted next-state output carries the input forward
        index = len(self.funcs)  # the entry function already occupies index 0
        self.body_index[body_name] = index
        self.funcs.append((self.type_index(params, results), c))
        return index


def compile_graph(module: dict[str, Any], graph_name: str | None = None,
                  limits: Limits | None = None) -> WasmProgram:
    """Validate ``module`` (same errors as the interpreter) and lower the selected graph to wasm."""
    orders = core.validate_module(module, limits)
    if core.has_refinements(module):
        raise WasmUnsupported("the wasm backend does not support refinement attributes")
    graphs = {g["name"]: g for g in module["graphs"]}
    selected = core.default_graph_name(list(graphs)) if graph_name is None else graph_name
    if selected not in graphs:
        raise NovaError(f"Unknown graph {selected!r}.")
    graph = graphs[selected]
    effective_limits = limits or core.DEFAULT_LIMITS
    estimated_region_work = _worst_case_region_work(graphs, selected)
    if estimated_region_work > effective_limits.max_region_work:
        raise _unsupported(
            f"conditional-region worst-case work {estimated_region_work} exceeds "
            f"the limit of {effective_limits.max_region_work}"
        )
    effective_limits = limits or core.DEFAULT_LIMITS
    inputs = [(n["id"], n["outputs"]["value"]) for n in graph["nodes"] if n["op"] == "core.input"]
    outputs = []
    output_producers = {}
    for name, ref in graph.get("outputs", {}).items():
        producer = core._split_ref(ref, name)[0]
        output_producers[name] = producer
        outputs.append((name, next(n["outputs"]["value"] for n in graph["nodes"] if n["id"] == producer)))

    array_inputs = [name for name, value_type in inputs if value_type == "f64[]"]
    array_outputs = [name for name, value_type in outputs if value_type == "f64[]"]
    transpose_nodes = [n for n in graph["nodes"] if n["op"] == "core.f64m.transpose"]
    memory_plan = None
    if array_inputs or array_outputs or transpose_nodes:
        if (len(array_inputs) != 1 or len(array_outputs) != 1 or len(transpose_nodes) != 1
                or output_producers[array_outputs[0]] != transpose_nodes[0]["id"]):
            raise _unsupported("WASM array ABI v1 requires one input array, one transpose, and one array output")
        transpose_input = core._split_ref(transpose_nodes[0]["inputs"]["matrix"], transpose_nodes[0]["id"])[0]
        if transpose_input != array_inputs[0]:
            raise _unsupported("matrix transpose input must be the graph's sole f64[] input")
        memory_plan = wasm_memory.plan_linear_memory(
            {array_inputs[0]: effective_limits.max_array_length},
            {array_outputs[0]: effective_limits.max_array_length},
            max_array_length=effective_limits.max_array_length,
        )

    low = _Lowering(module, orders, selected, effective_limits, memory_plan)
    low.check_graph(graph, True)
    params = []
    local_of: dict[str, int] = {}
    array_length_of: dict[str, int] = {}
    for name, value_type in inputs:
        local_of[name] = len(params)
        if value_type == "f64[]":
            array_length_of[name] = len(params) + 1
            params.extend([I32, I32])
        else:
            params.append(VT[value_type])

    entry = _Code(params, [I32])
    low.funcs.append((low.type_index(params, [I32]), entry))
    low.emit_nodes(graph, entry, local_of, True, array_length_of)
    for ensured in graph.get("ensures", []):
        entry.get(local_of[ensured]); entry.op("i32_eqz"); entry.if_()
        entry.fail(low.site(
            f"Graph {selected}: postcondition failed: {ensured}.",
            code=ErrorCode.POSTCONDITION_FAILED,
            category=ErrorCategory.EXECUTION,
        )); entry.end()

    global_entries: list[bytes] = []
    export_entries = [_name("run") + b"\x00" + _uleb(0)]
    output_globals: dict[str, tuple[int, int | None]] = {}
    global_index = 0
    for index, (name, value_type) in enumerate(outputs):
        if value_type == "f64[]":
            output_globals[name] = (global_index, global_index + 1)
            global_entries.extend([
                bytes([I32, 1, OP["i32c"]]) + _sleb(0) + bytes([OP["end"]]),
                bytes([I32, 1, OP["i32c"]]) + _sleb(0) + bytes([OP["end"]]),
            ])
            export_entries.extend([
                _name(f"out{index}_ptr") + b"\x03" + _uleb(global_index),
                _name(f"out{index}_len") + b"\x03" + _uleb(global_index + 1),
            ])
            global_index += 2
        else:
            output_globals[name] = (global_index, None)
            vt = VT[value_type]
            initial = bytes([OP["i32c"]]) + _sleb(0) if vt == I32 else bytes([OP["i64c"]]) + _sleb(0)
            global_entries.append(bytes([vt, 1]) + initial + bytes([OP["end"]]))
            export_entries.append(_name(f"out{index}") + b"\x03" + _uleb(global_index))
            global_index += 1

    for name, value_type in outputs:
        producer = output_producers[name]
        ptr_index, len_index = output_globals[name]
        if value_type == "f64[]":
            entry.get(local_of[producer]); entry.op("gset", _uleb(ptr_index))
            entry.get(array_length_of[producer]); entry.op("gset", _uleb(len_index))
        else:
            entry.get(local_of[producer]); entry.op("gset", _uleb(ptr_index))
    entry.c32(0)

    funcs = low.funcs
    entry_idx = next(i for i, (_, code) in enumerate(funcs) if code is entry)
    assert entry_idx == 0
    type_section = _section(1, _vec([
        b"\x60" + _vec([bytes([p]) for p in ps]) + _vec([bytes([r]) for r in rs]) for ps, rs in low.types]))
    func_section = _section(3, _vec([_uleb(t) for t, _ in funcs]))
    global_section = _section(6, _vec(global_entries))
    if memory_plan is not None:
        min_pages = memory_plan.memory_bytes // wasm_memory.WASM_PAGE_BYTES
        max_pages = wasm_memory.MAX_LINEAR_MEMORY_BYTES // wasm_memory.WASM_PAGE_BYTES
        memory_section = _section(5, _vec([b"\x01" + _uleb(min_pages) + _uleb(max_pages)]))
        export_entries.append(_name("memory") + b"\x02" + _uleb(0))
    else:
        memory_section = b""
    export_section = _section(7, _vec(export_entries))
    codes = []
    for _, code in funcs:
        body = code.body()
        codes.append(_uleb(len(body)) + body)
    code_section = _section(10, _vec(codes))
    wasm = (b"\x00asm\x01\x00\x00\x00" + type_section + func_section + memory_section
            + global_section + export_section + code_section)
    return WasmProgram(wasm, selected, inputs, outputs, low.sites, memory_plan)


# ------------------------------------------------------------------ running in Node --------------

_NODE_RUNNER = r"""
const jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = [];
for (const job of jobs) {
  try {
    const mod = new WebAssembly.Module(Buffer.from(job.wasm, 'base64'));
    const inst = new WebAssembly.Instance(mod, {});
    const args = [];
    for (let i = 0; i < job.types.length; i++) {
      const type = job.types[i];
      const value = job.args[i];
      if (type === 'f64[]') {
        const raw = Buffer.from(value.data, 'base64');
        if (raw.length !== value.length * 8) throw new Error('invalid f64[] input byte length');
        new Uint8Array(inst.exports.memory.buffer, value.pointer, raw.length).set(raw);
        args.push(value.pointer, value.length);
      } else {
        args.push(type === 'u64' ? BigInt.asIntN(64, BigInt(value)) :
                  type === 'i64' ? BigInt(value) : Number(value));
      }
    }
    const status = inst.exports.run(...args);
    if (status !== 0) { out.push({status}); continue; }
    const outs = job.outs.map((t, i) => {
      if (t === 'f64[]') {
        const pointer = Number(inst.exports['out' + i + '_ptr'].value);
        const length = Number(inst.exports['out' + i + '_len'].value);
        const raw = Buffer.from(new Uint8Array(inst.exports.memory.buffer, pointer, length * 8));
        return {type: 'f64[]', length, data: raw.toString('base64')};
      }
      return String(inst.exports['out' + i].value);
    });
    out.push({status, outs});
  } catch (e) { out.push({error: String(e)}); }
}
process.stdout.write(JSON.stringify(out));
"""


def node_path() -> str | None:
    return shutil.which("node")


def _decode_wasm_output(value: Any, value_type: str) -> Any:
    """Validate and decode one Node WASM output according to its declared type."""
    if value_type == "f64[]":
        if (not isinstance(value, dict) or set(value) != {"type", "length", "data"}
                or value.get("type") != "f64[]" or type(value.get("length")) is not int
                or value["length"] < 0 or not isinstance(value.get("data"), str)):
            raise NovaError("Node returned a malformed f64[] WebAssembly output.")
        try:
            raw = base64.b64decode(value["data"], validate=True)
            if base64.b64encode(raw).decode("ascii") != value["data"]:
                raise ValueError("non-canonical base64")
            decoded = wasm_memory.unpack_f64_array(raw)
        except (ValueError, NovaError):
            raise NovaError("Node returned an invalid f64[] WebAssembly output.") from None
        if len(decoded) != value["length"]:
            raise NovaError("Node returned an inconsistent f64[] output length.")
        return list(decoded)
    if not isinstance(value, str):
        raise NovaError("Node returned a non-string WebAssembly output.")
    if value_type == "bool":
        if value not in {"0", "1"}:
            raise NovaError("Node returned an invalid WebAssembly bool output.")
        return value == "1"
    try:
        parsed = int(value, 10)
    except (ValueError, OverflowError):
        raise NovaError("Node returned a non-integer WebAssembly output.") from None
    if str(parsed) != value:
        raise NovaError("Node returned a non-canonical WebAssembly integer output.")
    if value_type == "i32":
        if not I32_MIN <= parsed <= I32_MAX:
            raise NovaError("Node returned an out-of-range i32 WebAssembly output.")
        return parsed
    if value_type == "i64":
        if not I64_MIN <= parsed <= I64_MAX:
            raise NovaError("Node returned an out-of-range i64 WebAssembly output.")
        return parsed
    if value_type == "u64":
        # The WASM ABI stores u64 in an i64 global; high-bit values arrive signed.
        if not I64_MIN <= parsed <= I64_MAX:
            raise NovaError("Node returned an out-of-range u64 WebAssembly output.")
        return parsed & U64_MAX
    raise NovaError(f"Node returned an unsupported WebAssembly output type {value_type!r}.")


def _validate_batch_jobs(
    jobs: Any,
) -> tuple[list[tuple[WasmProgram, Mapping[str, Any]]], int]:
    """Validate batch shape and bound serialized work before allocating Node payloads."""
    if not isinstance(jobs, list):
        raise NovaError("WebAssembly batch jobs must be a list.")
    if len(jobs) > MAX_BATCH_JOBS:
        raise NovaError(f"WebAssembly batch exceeds {MAX_BATCH_JOBS} jobs.")

    total_wasm_bytes = 0
    total_linear_memory_bytes = 0
    total_values = 0
    normalized: list[tuple[WasmProgram, Mapping[str, Any]]] = []
    for index, job in enumerate(jobs):
        if not isinstance(job, tuple) or len(job) != 2:
            raise NovaError(f"WebAssembly batch job {index} must be a (program, inputs) pair.")
        program, provided = job
        if not isinstance(program, WasmProgram):
            raise NovaError(f"WebAssembly batch job {index} has an invalid program.")
        if type(program.wasm) is not bytes or not program.wasm:
            raise NovaError(f"WebAssembly batch job {index} has an invalid binary.")
        if not isinstance(program.graph, str) or not program.graph:
            raise NovaError(f"WebAssembly batch job {index} has an invalid graph name.")
        if not isinstance(program.params, list) or not isinstance(program.outputs, list):
            raise NovaError(f"WebAssembly batch job {index} has invalid signatures.")
        if not isinstance(program.sites, list) or not all(
            isinstance(site, dict)
            and isinstance(site.get("message"), str)
            and isinstance(site.get("code"), str)
            and isinstance(site.get("category"), str)
            for site in program.sites
        ):
            raise NovaError(f"WebAssembly batch job {index} has invalid error sites.")
        for label, signature in (("input", program.params), ("output", program.outputs)):
            names = set()
            for item in signature:
                if (not isinstance(item, tuple) or len(item) != 2
                        or not isinstance(item[0], str) or not item[0]
                        or not isinstance(item[1], str) or item[1] not in SUPPORTED_TYPES):
                    raise NovaError(
                        f"WebAssembly batch job {index} has an invalid {label} signature."
                    )
                if item[0] in names:
                    raise NovaError(
                        f"WebAssembly batch job {index} has duplicate {label} names."
                    )
                names.add(item[0])
        array_inputs = [name for name, value_type in program.params if value_type == "f64[]"]
        array_outputs = [name for name, value_type in program.outputs if value_type == "f64[]"]
        if array_inputs or array_outputs:
            if type(program.memory_plan) is not wasm_memory.LinearMemoryPlan:
                raise NovaError(f"WebAssembly batch job {index} is missing its validated array memory plan.")
            try:
                for name in array_inputs:
                    program.memory_plan.input_span(name)
                for name in array_outputs:
                    program.memory_plan.output_span(name)
            except KeyError:
                raise NovaError(f"WebAssembly batch job {index} array memory plan does not match its signature.") from None
            total_linear_memory_bytes += program.memory_plan.memory_bytes
            if total_linear_memory_bytes > MAX_BATCH_LINEAR_MEMORY_BYTES:
                raise NovaError(
                    f"WebAssembly batch linear memory exceeds {MAX_BATCH_LINEAR_MEMORY_BYTES} bytes."
                )
        if not isinstance(provided, Mapping):
            raise NovaError(f"WebAssembly batch job {index} inputs must be a mapping.")


        total_wasm_bytes += len(program.wasm)
        total_values += (
            len(program.params) + len(program.outputs) + len(program.sites) + len(provided)
        )
        if total_wasm_bytes > MAX_BATCH_WASM_BYTES:
            raise NovaError(
                f"WebAssembly batch binaries exceed {MAX_BATCH_WASM_BYTES} bytes."
            )
        if total_values > MAX_BATCH_VALUES:
            raise NovaError(
                f"WebAssembly batch metadata exceeds {MAX_BATCH_VALUES} entries."
            )
        normalized.append((program, provided))
    return normalized, total_wasm_bytes


def run_batch(jobs: list[tuple[WasmProgram, Mapping[str, Any]]]) -> list[dict[str, Any] | NovaError]:
    """Run a bounded batch in one Node process.

    Total jobs, wasm bytes, and signature/error-site entries are capped before
    JSON/base64 payload construction. This limits host-side memory amplification;
    it does not turn Node execution into a security sandbox.
    """
    normalized, _ = _validate_batch_jobs(jobs)
    if not normalized:
        return []
    node = node_path()
    if node is None:
        raise NovaError("The wasm backend needs Node.js (`node`) on PATH to run code.")
    results: list[Any] = [None] * len(normalized)
    payload, slots = [], []
    for i, (prog, provided) in enumerate(normalized):
        graph_stub = {"name": prog.graph, "nodes": [
            {"id": n, "op": "core.input", "outputs": {"value": t}} for n, t in prog.params]}
        try:
            bound = core.bind_inputs(graph_stub, provided)
        except NovaError as exc:
            results[i] = exc
            continue
        encoded_args = []
        for name, value_type in prog.params:
            value = bound[name]
            if value_type == "f64[]":
                if prog.memory_plan is None:
                    raise NovaError("WASM f64[] input has no validated linear-memory plan.")
                span = prog.memory_plan.input_span(name)
                packed = wasm_memory.pack_f64_array(value)
                if len(packed) > span.byte_length:
                    raise NovaError("WASM f64[] input exceeds its planned capacity.")
                encoded_args.append({
                    "pointer": span.pointer,
                    "length": len(value),
                    "data": base64.b64encode(packed).decode("ascii"),
                })
            else:
                encoded_args.append(int(value) if value_type == "bool" else str(value))
        payload.append({"wasm": base64.b64encode(prog.wasm).decode(), "types": [t for _, t in prog.params],
                        "args": encoded_args, "outs": [t for _, t in prog.outputs]})
        slots.append(i)
    if payload:
        try:
            proc = subprocess.run(
                [node, "-e", _NODE_RUNNER], input=json.dumps(payload), capture_output=True,
                text=True, timeout=300,
            )
        except subprocess.TimeoutExpired:
            raise NovaError("Node timed out while running the WebAssembly batch.") from None
        except OSError as exc:
            raise NovaError(f"Could not start Node for WebAssembly execution: {exc}") from None
        if proc.returncode != 0:
            raise NovaError(f"Node failed: {proc.stderr.strip()[:300]}")
        try:
            decoded = json.loads(proc.stdout)
        except (ValueError, RecursionError) as exc:
            raise NovaError(f"Node returned invalid batch JSON: {str(exc)[:200]}") from None
        if not isinstance(decoded, list) or len(decoded) != len(slots):
            count = len(decoded) if isinstance(decoded, list) else "a non-list response"
            raise NovaError(f"Node returned {count} results for {len(slots)} jobs.")
        for slot, raw in zip(slots, decoded):
            prog = normalized[slot][0]
            if not isinstance(raw, dict):
                raise NovaError("Node returned a malformed batch result.")
            if "error" in raw:
                if not isinstance(raw["error"], str):
                    raise NovaError("Node returned a malformed runtime error.")
                results[slot] = NovaError(f"WebAssembly runtime error: {raw['error'][:200]}")
                continue
            status = raw.get("status")
            if type(status) is not int or status < 0 or status > len(prog.sites):
                raise NovaError("Node returned an invalid WebAssembly status code.")
            if status != 0:
                site = prog.sites[status - 1]
                results[slot] = NovaError(
                    site["message"], code=site["code"], category=site["category"],
                    payload={"wasm_status": status},
                )
                continue
            outs = raw.get("outs")
            if not isinstance(outs, list) or len(outs) != len(prog.outputs):
                raise NovaError("Node returned a malformed WebAssembly output vector.")
            for value, (_, value_type) in zip(outs, prog.outputs):
                if value_type == "f64[]":
                    if not isinstance(value, dict):
                        raise NovaError("Node returned a malformed f64[] WebAssembly output.")
                elif not isinstance(value, str):
                    raise NovaError("Node returned a malformed scalar WebAssembly output.")
            results[slot] = {
                name: _decode_wasm_output(outs[k], t)
                for k, (name, t) in enumerate(prog.outputs)
            }
    return results


def execute_module_wasm(module: dict[str, Any], graph_name: str | None = None,
                        capabilities: Mapping[str, Capability] | None = None,
                        inputs: Mapping[str, Any] | None = None,
                        limits: Limits | None = None) -> dict[str, Any]:
    """Drop-in for ``nova.core.execute_module`` over the supported subset."""
    program = compile_graph(module, graph_name, limits)
    (result,) = run_batch([(program, {} if inputs is None else inputs)])
    if isinstance(result, NovaError):
        raise result
    return result
