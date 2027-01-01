#!/usr/bin/env python3
"""Independent scientific oracle and cross-language comparison harness (U11-4).

Reference values are computed by independent Python/std-lib logic (math/fractions)
and selected scalar cases are cross-checked against Node.js. NOVA results are
compared to those oracles; NOVA is not used to produce the expected value.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.core import execute_module  # noqa: E402
from nova.signal import fir_filter  # noqa: E402


def _mod(nodes: list[dict[str, Any]], outputs: dict[str, str], name: str = "oracle") -> dict[str, Any]:
    return {"format": "nova.graph/0.1", "module": name, "graphs": [{"name": "main", "nodes": nodes, "outputs": outputs}]}


def _const(nid: str, typ: str, val: Any) -> dict[str, Any]:
    return {"id": nid, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": typ}, "attributes": {"value": val}}


@dataclass(frozen=True)
class OracleCase:
    name: str
    kind: str
    module: dict[str, Any]
    output: str
    expected: Any
    node_expr: str | None = None
    tol: float = 0.0


def _f64_close(a: float, b: float, tol: float = 1e-12) -> bool:
    return math.isclose(a, b, rel_tol=0.0, abs_tol=tol)


def _convolution_reference(samples: list[float], kernel: list[float]) -> list[float]:
    """Full FIR convolution written independently of nova.signal."""
    out = [Fraction(0)] * (len(samples) + len(kernel) - 1)
    for i, sample in enumerate(samples):
        for j, coefficient in enumerate(kernel):
            out[i + j] += Fraction(sample) * Fraction(coefficient)
    return [float(value) for value in out]


def cases() -> list[OracleCase]:
    # Independent Python references
    add_ref = 7 + 6
    mul_ref = (7 + 6) * 3
    div_ref = 7.0 / 2.0
    dot_ref = sum(x * y for x, y in zip([1.0, 2.0, 3.0], [4.0, 5.0, 6.0]))
    mean_ref = sum([1.0, 2.0, 3.0, 4.0]) / 4.0
    var_ref = sum((x - mean_ref) ** 2 for x in [1.0, 2.0, 3.0, 4.0]) / 3.0
    fir_ref = _convolution_reference([1.0, 2.0, 3.0, 4.0], [0.25, 0.25, 0.25, 0.25])
    # rational reference for exactness sanity
    frac_ref = float(Fraction(1, 3) + Fraction(1, 6))
    matmul_ref = [19.0, 22.0, 43.0, 50.0]  # [[1,2],[3,4]] * [[5,6],[7,8]]

    return [
        OracleCase(
            name="i32_add_checked",
            kind="scalar",
            module=_mod([
                _const("a", "i32", 7), _const("b", "i32", 6),
                {"id": "r", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "i32"}},
            ], {"out": "r.value"}),
            output="out",
            expected=add_ref,
            node_expr="7 + 6",
        ),
        OracleCase(
            name="i32_chain_mul",
            kind="scalar",
            module=_mod([
                _const("a", "i32", 7), _const("b", "i32", 6), _const("three", "i32", 3),
                {"id": "sum", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "i32"}},
                {"id": "prod", "op": "core.i32.mul.checked", "version": 1, "inputs": {"left": "sum.value", "right": "three.value"}, "outputs": {"value": "i32"}},
            ], {"out": "prod.value"}),
            output="out",
            expected=mul_ref,
            node_expr="(7 + 6) * 3",
        ),
        OracleCase(
            name="f64_div",
            kind="scalar",
            module=_mod([
                _const("a", "f64", 7.0), _const("b", "f64", 2.0),
                {"id": "r", "op": "core.f64.div", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "f64"}},
            ], {"out": "r.value"}),
            output="out",
            expected=div_ref,
            node_expr="7 / 2",
            tol=1e-12,
        ),
        OracleCase(
            name="f64_rational_sum",
            kind="scalar",
            module=_mod([
                _const("a", "f64", 1.0 / 3.0), _const("b", "f64", 1.0 / 6.0),
                {"id": "r", "op": "core.f64.add", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "f64"}},
            ], {"out": "r.value"}),
            output="out",
            expected=frac_ref,
            node_expr="1/3 + 1/6",
            tol=1e-12,
        ),
        OracleCase(
            name="f64a_dot",
            kind="array",
            module=_mod([
                _const("x", "f64[]", [1.0, 2.0, 3.0]), _const("y", "f64[]", [4.0, 5.0, 6.0]),
                {"id": "r", "op": "core.f64a.dot", "version": 1, "inputs": {"left": "x.value", "right": "y.value"}, "outputs": {"value": "f64"}},
            ], {"out": "r.value"}),
            output="out",
            expected=dot_ref,
            tol=1e-12,
        ),
        OracleCase(
            name="f64a_mean_var",
            kind="array",
            module=_mod([
                _const("x", "f64[]", [1.0, 2.0, 3.0, 4.0]),
                {"id": "m", "op": "core.f64a.mean", "version": 1, "inputs": {"array": "x.value"}, "outputs": {"value": "f64"}},
                {"id": "v", "op": "core.f64a.var.sample", "version": 1, "inputs": {"array": "x.value"}, "outputs": {"value": "f64"}},
            ], {"mean": "m.value", "var": "v.value"}),
            output="__multi__",
            expected={"mean": mean_ref, "var": var_ref},
            tol=1e-12,
        ),
        OracleCase(
            name="f64m_matmul",
            kind="matrix",
            module=_mod([
                _const("a", "f64[]", [1.0, 2.0, 3.0, 4.0]),
                _const("b", "f64[]", [5.0, 6.0, 7.0, 8.0]),
                _const("rows", "i32", 2), _const("inner", "i32", 2), _const("cols", "i32", 2),
                {"id": "r", "op": "core.f64m.matmul", "version": 1,
                 "inputs": {"left": "a.value", "right": "b.value", "rows": "rows.value", "inner": "inner.value", "columns": "cols.value"},
                 "outputs": {"value": "f64[]"}},
            ], {"out": "r.value"}),
            output="out",
            expected=matmul_ref,
            tol=1e-12,
        ),
        OracleCase(
            name="signal_fir_filter",
            kind="signal",
            module=None,  # library-level oracle case
            output="out",
            expected=fir_ref,
            tol=1e-12,
        ),
    ]


def _compare(actual: Any, expected: Any, tol: float = 0.0) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            return False
        return all(_compare(actual[k], expected[k], tol) for k in expected)
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_compare(a, b, tol) for a, b in zip(actual, expected))
    if isinstance(expected, float):
        return isinstance(actual, (int, float)) and _f64_close(float(actual), expected, tol)
    return actual == expected


def run_case(case: OracleCase) -> dict[str, Any]:
    if case.module is None:
        if case.name == "signal_fir_filter":
            actual = list(fir_filter([1.0, 2.0, 3.0, 4.0], [0.25, 0.25, 0.25, 0.25]))
        else:
            raise ValueError(f"unknown library case {case.name}")
    else:
        result = execute_module(case.module)
        actual = result if case.output == "__multi__" else result[case.output]
    ok = _compare(actual, case.expected, case.tol)
    return {"name": case.name, "kind": case.kind, "ok": ok, "expected": case.expected, "actual": actual}


def run_all() -> dict[str, Any]:
    results = [run_case(c) for c in cases()]
    return {"ok": all(r["ok"] for r in results), "count": len(results), "results": results}


def run_cross_language(node_bin: str | None = None) -> dict[str, Any]:
    node = node_bin or shutil.which("node")
    if not node:
        raise RuntimeError("node is required for cross-language comparison")
    results = []
    for case in cases():
        if not case.node_expr:
            continue
        proc = subprocess.run([node, "-e", f"console.log(String({case.node_expr}))"], capture_output=True, text=True)
        if proc.returncode != 0:
            results.append({"name": case.name, "ok": False, "error": proc.stderr.strip()})
            continue
        raw = proc.stdout.strip()
        node_value: Any = float(raw) if ("." in raw or "e" in raw.lower()) else int(raw)
        ok = _compare(node_value, case.expected, case.tol)
        results.append({"name": case.name, "ok": ok, "node": node_value, "expected": case.expected, "expr": case.node_expr})
    return {"ok": all(r["ok"] for r in results), "count": len(results), "results": results}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="NOVA scientific oracle / cross-language harness")
    p.add_argument("--list", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--cross-language", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if args.list:
        payload = [{"name": c.name, "kind": c.kind, "cross_language": bool(c.node_expr)} for c in cases()]
        print(json.dumps(payload, indent=2))
        return 0
    reports = {}
    if args.check or (not args.cross_language):
        reports["nova_vs_reference"] = run_all()
    if args.cross_language:
        reports["node_vs_reference"] = run_cross_language()
    ok = all(v.get("ok") for v in reports.values())
    reports["ok"] = ok
    if args.json or True:
        print(json.dumps(reports, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
