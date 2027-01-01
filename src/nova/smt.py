"""SMT integration for selected NOVA contracts (U12-4).

Uses Z3 when available. Records solver/version provenance in every result.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

MAX_SMT_VARS = 32


def _require_z3():
    try:
        import z3  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "z3-solver is required for SMT integration (install package 'z3-solver')"
        ) from e
    return z3


def _solver_provenance(z3) -> dict[str, str]:
    ver = getattr(z3, "get_version_string", None)
    version = ver() if callable(ver) else "unknown"
    # z3 module may also expose Z3_get_full_version
    try:
        full = z3.Z3_get_full_version().decode() if hasattr(z3, 'Z3_get_full_version') else version
    except Exception:
        full = version
    return {"solver": "z3", "solver_version": str(version), "solver_full_version": str(full)}


def _bv_const(z3, name: str, ty: str):
    if ty == 'i32':
        return z3.BitVec(name, 32)
    if ty == 'bool':
        return z3.Bool(name)
    raise ValueError(f'unsupported type: {ty}')


def _as_bv32(z3, expr):
    # ensure bitvector width 32
    return expr


def _z3_expr(z3, expr: Any, env: dict[str, Any]):
    if isinstance(expr, dict) and 'var' in expr:
        name = expr['var']
        if name not in env:
            raise ValueError(f'unknown var: {name}')
        return env[name]
    if isinstance(expr, dict) and 'const' in expr:
        v = expr['const']
        if isinstance(v, bool):
            return z3.BoolVal(v)
        if isinstance(v, int) and not isinstance(v, bool):
            # treat as i32 bitvector constant
            return z3.BitVecVal(int(v), 32)
        raise ValueError('unsupported const')
    if not isinstance(expr, dict) or 'op' not in expr:
        raise ValueError('invalid expr')
    op = expr['op']
    if op == 'not':
        return z3.Not(_z3_expr(z3, expr['arg'], env))
    if op in ('and', 'or'):
        vals = [_z3_expr(z3, a, env) for a in expr.get('args', [])]
        if not vals:
            raise ValueError('empty bool op')
        return z3.And(*vals) if op == 'and' else z3.Or(*vals)
    if op == 'implies':
        return z3.Implies(_z3_expr(z3, expr['left'], env), _z3_expr(z3, expr['right'], env))
    if op in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        if op == 'eq':
            return l == r
        if op == 'ne':
            return l != r
        # signed comparisons for i32 bitvectors
        if op == 'lt':
            return l < r
        if op == 'le':
            return l <= r
        if op == 'gt':
            return l > r
        if op == 'ge':
            return l >= r
    if op in ('add', 'sub', 'mul'):
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        if op == 'add':
            return l + r
        if op == 'sub':
            return l - r
        if op == 'mul':
            return l * r
    if op == 'div':
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        return l / r
    if op == 'mod':
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        return l % r
    if op == 'overflow_add':
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        return z3.BVAddNoOverflow(l, r, True) == False  # noqa: E712
    if op == 'overflow_sub':
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        return z3.BVSubNoOverflow(l, r) == False  # noqa: E712
    if op == 'overflow_mul':
        l = _z3_expr(z3, expr['left'], env)
        r = _z3_expr(z3, expr['right'], env)
        return z3.BVMulNoOverflow(l, r, True) == False  # noqa: E712
    raise ValueError(f'unsupported op: {op}')


def _model_value(z3, model, sym, ty: str):
    val = model.evaluate(sym, model_completion=True)
    if ty == 'bool':
        return bool(z3.is_true(val))
    # i32 bitvector
    try:
        n = val.as_signed_long()
    except Exception:
        n = val.as_long()
    # normalize to signed i32 range
    if n > 2**31 - 1:
        n -= 2**32
    return int(n)


def selected_contracts() -> list[dict]:
    """Built-in selected contracts for SMT integration."""
    return [
        {
            "format": "nova.smt/0.1",
            "name": "i32_add_commutative",
            "vars": {"a": {"type": "i32"}, "b": {"type": "i32"}},
            "property": {"op": "eq", "left": {"op": "add", "left": {"var": "a"}, "right": {"var": "b"}},
                         "right": {"op": "add", "left": {"var": "b"}, "right": {"var": "a"}}},
        },
        {
            "format": "nova.smt/0.1",
            "name": "i32_mul_commutative",
            "vars": {"a": {"type": "i32"}, "b": {"type": "i32"}},
            "property": {"op": "eq", "left": {"op": "mul", "left": {"var": "a"}, "right": {"var": "b"}},
                         "right": {"op": "mul", "left": {"var": "b"}, "right": {"var": "a"}}},
        },
        {
            "format": "nova.smt/0.1",
            "name": "i32_add_no_signed_overflow_universal",
            "vars": {"a": {"type": "i32"}, "b": {"type": "i32"}},
            "property": {"op": "not", "arg": {"op": "overflow_add", "left": {"var": "a"}, "right": {"var": "b"}}},
        },
        {
            "format": "nova.smt/0.1",
            "name": "i32_divisor_zero_is_possible",
            "vars": {"b": {"type": "i32"}},
            # property states b is never zero; SMT should find counterexample b==0
            "property": {"op": "ne", "left": {"var": "b"}, "right": {"const": 0}},
        },
    ]


def check_smt(spec: dict) -> dict:
    """Check a selected contract/property with SMT and return provenance.

    Spec format (nova.smt/0.1):
      {"format":"nova.smt/0.1","name":"...","vars":{"a":{"type":"i32"}}, "property": <expr>}
    Property is proved when no counterexample exists.
    """
    z3 = _require_z3()
    if spec.get('format') != 'nova.smt/0.1':
        raise ValueError('unsupported format')
    name = str(spec.get('name', 'property'))
    vars_spec = spec.get('vars')
    if not isinstance(vars_spec, dict) or not vars_spec:
        raise ValueError('vars must be a non-empty object')
    if len(vars_spec) > MAX_SMT_VARS:
        raise ValueError('too many vars')
    env: dict[str, Any] = {}
    for vname, vspec in vars_spec.items():
        if not isinstance(vspec, dict):
            raise ValueError('invalid var spec')
        env[vname] = _bv_const(z3, vname, vspec.get('type'))
    prop = spec['property']
    prop_z3 = _z3_expr(z3, prop, env)

    s = z3.Solver()
    # counterexample exists when property is false
    s.add(z3.Not(prop_z3))
    status = s.check()
    prov = _solver_provenance(z3)
    result: dict[str, Any] = {
        'format': 'nova.smt.result/0.1',
        'name': name,
        'property': prop,
        'vars': vars_spec,
        **prov,
    }
    if status == z3.unsat:
        result['status'] = 'proved'
        result['counterexample'] = None
    elif status == z3.sat:
        m = s.model()
        witness = {vname: _model_value(z3, m, sym, vars_spec[vname]['type']) for vname, sym in env.items()}
        result['status'] = 'counterexample'
        result['counterexample'] = witness
    else:
        result['status'] = 'unknown'
        result['counterexample'] = None
        result['reason'] = str(status)
    canon = json.dumps({k: result[k] for k in sorted(result) if k != 'digest'}, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    result['digest'] = hashlib.sha256(canon).hexdigest()
    return result