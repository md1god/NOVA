#!/usr/bin/env python3
"""Deterministic property/conformance corpus generator for U1-4.

Generates conformance/property/manifest.json from reference interpreter outcomes.
This is evidence-oriented (bounded/seeded), not proof of correctness.

Usage:
  python3 tools/generate_conformance.py          # write manifest
  python3 tools/generate_conformance.py --check  # fail if manifest differs
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.core import Limits, NovaError, execute_module, validate_module  # noqa: E402

MANIFEST = ROOT / "conformance" / "property" / "manifest.json"
MAX_ARRAY = Limits().max_array_length

I32 = [0, 1, -1, 2**31 - 1, -2**31]
I64 = [0, 1, -1, 2**63 - 1, -2**63]
U64 = [0, 1, 2**64 - 1]
F64 = [0.0, -0.0, 1.0, -1.0, 5e-324, 2.225073858507201e-308, 2.2250738585072004e-308,
       1.7976931348623157e308, 1e-300, 1e308]
BOOL = [False, True]


def scalar_module(type_name: str, op: str, n_inputs: int, out_type: str) -> dict:
    nodes = []
    for i in range(n_inputs):
        nodes.append({"id": f"x{i}", "op": "core.input", "version": 1,
                      "inputs": {}, "outputs": {"value": type_name}, "attributes": {}})
    inputs = {"left": "x0.value", "right": "x1.value"} if n_inputs == 2 else {"value": "x0.value"}
    # some ops use condition/if_true/if_false but we don't build select here
    if op == "core.bool.select":
        inputs = {"condition": "x0.value", "if_true": "x1.value", "if_false": "x2.value"}
    nodes.append({"id": "r", "op": op, "version": 1, "inputs": inputs,
                  "outputs": {"value": out_type}, "attributes": {}})
    return {"format": "nova.graph/0.1", "module": "prop", "graphs": [
        {"name": "main", "nodes": nodes, "outputs": {"out": "r.value"}}]}


def outcome(module: dict, inputs: dict) -> dict:
    try:
        validate_module(module)
        res = execute_module(module, "main", inputs=inputs)
        return {"kind": "ok", "result": res}
    except NovaError as exc:
        return {"kind": "err", "code": exc.code, "category": exc.category}


def add_case(cases: list, name: str, module: dict, inputs: dict) -> None:
    cases.append({"name": name, "graph": "main", "inputs": inputs,
                  "module": module, "expect": outcome(module, inputs)})


def _op_tag(op: str) -> str:
    parts = op.split('.')
    # core.i32.add.checked -> add.checked, core.bool.not -> not
    return ".".join(parts[2:])


def gen_i32(cases: list) -> None:
    ops2 = [
        ("core.i32.add.checked", "i32"), ("core.i32.sub.checked", "i32"),
        ("core.i32.mul.checked", "i32"), ("core.i32.div.checked", "i32"),
        ("core.i32.rem.checked", "i32"),
        ("core.i32.eq", "bool"), ("core.i32.lt", "bool"),
        ("core.i32.ne", "bool"), ("core.i32.le", "bool"),
    ]
    rng = random.Random(1404)
    for op, out_t in ops2:
        mod = scalar_module("i32", op, 2, out_t)
        tag = _op_tag(op)
        for a in I32:
            for b in I32:
                add_case(cases, f"i32/{tag}/b/{a}_{b}", mod, {"x0": a, "x1": b})
        for i in range(20):
            a = rng.choice(I32) if i < 8 else rng.randint(-2**31, 2**31 - 1)
            b = rng.choice(I32) if i < 8 else rng.randint(-2**31, 2**31 - 1)
            add_case(cases, f"i32/{tag}/r{i}/{a}_{b}", mod, {"x0": a, "x1": b})



def gen_i64(cases: list) -> None:
    ops2 = [
        ("core.i64.add.checked", "i64"), ("core.i64.sub.checked", "i64"),
        ("core.i64.mul.checked", "i64"), ("core.i64.div.checked", "i64"),
        ("core.i64.rem.checked", "i64"), ("core.i64.eq", "bool"), ("core.i64.lt", "bool"),
        ("core.i64.ne", "bool"), ("core.i64.le", "bool"),
    ]
    rng = random.Random(1404)
    for op, out_t in ops2:
        mod = scalar_module("i64", op, 2, out_t)
        tag = _op_tag(op)
        for a in I64:
            for b in I64:
                add_case(cases, f"i64/{tag}/b/{a}_{b}", mod, {"x0": a, "x1": b})
        for i in range(12):
            a = rng.choice(I64) if i < 6 else rng.randint(-2**63, 2**63 - 1)
            b = rng.choice(I64) if i < 6 else rng.randint(-2**63, 2**63 - 1)
            add_case(cases, f"i64/{tag}/r{i}/{a}_{b}", mod, {"x0": a, "x1": b})


def gen_u64(cases: list) -> None:
    ops2 = [
        ("core.u64.add.checked", "u64"), ("core.u64.sub.checked", "u64"),
        ("core.u64.mul.checked", "u64"), ("core.u64.div.checked", "u64"),
        ("core.u64.rem.checked", "u64"), ("core.u64.eq", "bool"), ("core.u64.lt", "bool"),
        ("core.u64.ne", "bool"), ("core.u64.le", "bool"),
    ]
    rng = random.Random(1404)
    for op, out_t in ops2:
        mod = scalar_module("u64", op, 2, out_t)
        tag = _op_tag(op)
        for a in U64:
            for b in U64:
                add_case(cases, f"u64/{tag}/b/{a}_{b}", mod, {"x0": a, "x1": b})
        for i in range(12):
            a = rng.choice(U64) if i < 6 else rng.getrandbits(64)
            b = rng.choice(U64) if i < 6 else rng.getrandbits(64)
            add_case(cases, f"u64/{tag}/r{i}/{a}_{b}", mod, {"x0": a, "x1": b})


def _fname(v: float) -> str:
    # stable, filename-safe token for floats including -0.0
    if math.isnan(v):
        return "nan"
    if math.isinf(v):
        return "inf" if v > 0 else "-inf"
    if v == 0.0:
        return "-0.0" if math.copysign(1.0, v) < 0 else "0.0"
    return repr(v).replace("+", "")


def gen_f64(cases: list) -> None:
    ops2 = [
        ("core.f64.add", "f64"), ("core.f64.sub", "f64"),
        ("core.f64.mul", "f64"), ("core.f64.div", "f64"),
        ("core.f64.lt", "bool"), ("core.f64.eq", "bool"), ("core.f64.le", "bool"),
    ]
    rng = random.Random(1404)
    for op, out_t in ops2:
        mod = scalar_module("f64", op, 2, out_t)
        tag = _op_tag(op)
        # boundary pairs (each boundary paired with representative set; boundaries always included)
        reps = [0.0, -0.0, 1.0, -1.0, 1.7976931348623157e308]
        seen = set()
        for a in F64:
            for b in reps:
                seen.add((a, b))
                seen.add((b, a))
        for a, b in sorted(seen, key=lambda x: (_fname(x[0]), _fname(x[1]))):
            add_case(cases, f"f64/{tag}/b/{_fname(a)}_{_fname(b)}", mod, {"x0": a, "x1": b})
        for i in range(15):
            a = rng.choice(F64) if i < 8 else math.ldexp(rng.uniform(-1, 1), rng.randint(-1022, 1023))
            b = rng.choice(F64) if i < 8 else math.ldexp(rng.uniform(-1, 1), rng.randint(-1022, 1023))
            add_case(cases, f"f64/{tag}/r{i}/{_fname(a)}_{_fname(b)}", mod, {"x0": a, "x1": b})
    for op in ["core.f64.neg", "core.f64.abs"]:
        out_t = "f64"
        mod = scalar_module("f64", op, 1, out_t)
        tag = _op_tag(op)
        for a in F64:
            add_case(cases, f"f64/{tag}/b/{_fname(a)}", mod, {"x0": a})


def gen_bool(cases: list) -> None:
    for op, n, out_t in [("core.bool.not", 1, "bool"), ("core.bool.and", 2, "bool"), ("core.bool.or", 2, "bool")]:
        mod = scalar_module("bool", op, n, out_t)
        tag = _op_tag(op)
        if n == 1:
            for a in BOOL:
                add_case(cases, f"bool/{tag}/b/{a}", mod, {"x0": a})
        else:
            for a in BOOL:
                for b in BOOL:
                    add_case(cases, f"bool/{tag}/b/{a}_{b}", mod, {"x0": a, "x1": b})
    # select
    mod = {"format": "nova.graph/0.1", "module": "prop", "graphs": [{"name": "main", "nodes": [
        {"id": "c", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {}},
        {"id": "t", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
        {"id": "f", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
        {"id": "r", "op": "core.bool.select", "version": 1,
         "inputs": {"condition": "c.value", "if_true": "t.value", "if_false": "f.value"},
         "outputs": {"value": "i32"}, "attributes": {}},
    ], "outputs": {"out": "r.value"}}]}
    for c in BOOL:
        for t in [0, 1, -1, 2**31 - 1, -2**31]:
            for f in [0, 1, -1]:
                add_case(cases, f"bool/select/b/{c}_{t}_{f}", mod, {"c": c, "t": t, "f": f})


def build_manifest() -> dict:
    cases: list = []
    gen_i32(cases)
    gen_i64(cases)
    gen_u64(cases)
    gen_f64(cases)
    gen_bool(cases)
    # stable sort by name then inputs
    cases.sort(key=lambda c: (c["name"], json.dumps(c["inputs"], sort_keys=True)))
    return {
        "format": "nova.property-manifest/0.1",
        "generated_by": "tools/generate_conformance.py",
        "note": "Bounded/seeded reference-interpreter outcomes. Evidence, not proof.",
        "case_count": len(cases),
        "cases": cases,
    }


def canonical_json(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Fail if manifest is out of date")
    args = ap.parse_args(argv)
    manifest = build_manifest()
    text = canonical_json(manifest)
    if args.check:
        if not MANIFEST.exists():
            print(f"MISSING: {MANIFEST}")
            return 1
        existing = MANIFEST.read_text(encoding="utf-8")
        if existing != text:
            print(f"STALE: {MANIFEST} differs from generator output")
            return 1
        print(f"OK: {MANIFEST} is up to date ({manifest['case_count']} cases)")
        return 0
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(text, encoding="utf-8")
    print(f"WROTE {MANIFEST} ({manifest['case_count']} cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
