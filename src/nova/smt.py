from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Callable

from .errors import ErrorCategory, ErrorCode, NovaError

MAX_SMT_VARS = 32
MAX_SMT_TIMEOUT_MS = 5_000


class SmtError(NovaError, ValueError):
    """Typed SMT error that remains catchable as ValueError."""


class SmtConstantOutOfRangeError(SmtError):
    """Raised when an i32 contract constant is outside the signed 32-bit range."""

    def __init__(self, value: int) -> None:
        super().__init__(
            f'i32 constant out of range: {value}',
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={'value': value, 'min': -(2**31), 'max': 2**31 - 1},
        )


@dataclass(frozen=True)
class SolverProvenance:
    solver: str
    version: str
    mode: str  # 'z3' or 'builtin-bounded'


@dataclass(frozen=True)
class SmtResult:
    status: str  # 'unsat' | 'sat' | 'unknown'
    model: dict | None
    provenance: SolverProvenance


def _builtin_version() -> str:
    return 'nova-bounded-smt-0.1'


def provenance() -> SolverProvenance:
    try:
        import z3  # type: ignore
        ver = getattr(z3, 'get_version_string', lambda: 'unknown')()
        return SolverProvenance('z3', str(ver), 'z3')
    except Exception:
        return SolverProvenance('builtin-bounded', _builtin_version(), 'builtin-bounded')


def check_i32_add_no_overflow() -> SmtResult:
    '''Selected contract: exists i32 a,b where checked add overflows? (sat means counterexample).'''
    prov = provenance()
    if prov.mode == 'z3':
        import z3  # type: ignore
        a, b = z3.BitVecs('a b', 32)
        s = z3.Solver()
        s.set(timeout=MAX_SMT_TIMEOUT_MS)
        # overflow for signed add when not in i32 range
        res = a + b
        # signed overflow condition
        s.add(z3.Or(z3.And(a >= 0, b >= 0, res < 0), z3.And(a < 0, b < 0, res >= 0)))
        r = s.check()
        if r == z3.sat:
            m = s.model()
            return SmtResult('sat', {'a': int(m[a].as_signed_long()), 'b': int(m[b].as_signed_long())}, prov)
        if r == z3.unsat:
            return SmtResult('unsat', None, prov)
        return SmtResult('unknown', None, prov)
    # builtin bounded: find witness in edge domain
    edges = [-(2**31), -1, 0, 1, 2**31-1]
    for a in edges:
        for b in edges:
            s = a + b
            if s < -(2**31) or s > 2**31 - 1:
                return SmtResult('sat', {'a': a, 'b': b}, prov)
    return SmtResult('unknown', None, prov)


def check_bool_not_involution() -> SmtResult:
    '''Selected contract: not(not(x)) == x for all bool. unsat means no counterexample.'''
    prov = provenance()
    if prov.mode == 'z3':
        import z3  # type: ignore
        x = z3.Bool('x')
        s = z3.Solver()
        s.set(timeout=MAX_SMT_TIMEOUT_MS)
        s.add(z3.Not(z3.Not(z3.Not(x)) == x))  # look for counterexample to not(not(x)) == x
        r = s.check()
        if r == z3.sat:
            m = s.model()
            return SmtResult('sat', {'x': bool(z3.is_true(m.evaluate(x, model_completion=True)))}, prov)
        if r == z3.unsat:
            return SmtResult('unsat', None, prov)
        return SmtResult('unknown', None, prov)
    # bounded exhaustive for bool
    for x in (False, True):
        if (not (not x)) != x:
            return SmtResult('sat', {'x': x}, prov)
    return SmtResult('unsat', None, prov)


# --- Generic contract SMT engine (U12-4) ---

def _require_z3():
    try:
        import z3  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "z3-solver is required for SMT integration (optional extra 'smt')"
        ) from e
    return z3


def _solver_provenance(z3) -> dict[str, str]:
    ver = getattr(z3, "get_version_string", None)
    version = ver() if callable(ver) else "unknown"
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


def _z3_expr(z3, expr: Any, env: dict[str, Any], defined: list[Any] | None = None):
    if isinstance(expr, dict) and 'var' in expr:
        name = expr['var']
        if name not in env:
            raise ValueError(f'unknown var: {name}')
        return env[name]
    if isinstance(expr, dict) and 'const' in expr:
        v = expr['const']
        if isinstance(v, bool):
            return z3.BoolVal(v)
        if isinstance(v, int):
            # reject out-of-range i32 constants instead of silently wrapping
            if v < -(2**31) or v > 2**31 - 1:
                raise SmtConstantOutOfRangeError(v)
            return z3.BitVecVal(v, 32)
        raise ValueError('unsupported const')
    if not isinstance(expr, dict) or 'op' not in expr:
        raise ValueError('invalid expr')
    op = expr['op']
    if op == 'not':
        return z3.Not(_z3_expr(z3, expr['arg'], env, defined))
    if op in ('and', 'or'):
        vals = [_z3_expr(z3, a, env, defined) for a in expr.get('args', [])]
        if not vals:
            raise ValueError('empty bool op')
        return z3.And(*vals) if op == 'and' else z3.Or(*vals)
    if op == 'implies':
        return z3.Implies(_z3_expr(z3, expr['left'], env, defined), _z3_expr(z3, expr['right'], env, defined))
    if op in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        if op == 'eq':
            return l == r
        if op == 'ne':
            return l != r
        if op == 'lt':
            return l < r
        if op == 'le':
            return l <= r
        if op == 'gt':
            return l > r
        if op == 'ge':
            return l >= r
    if op in ('add', 'sub', 'mul'):
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        if op == 'add':
            return l + r
        if op == 'sub':
            return l - r
        if op == 'mul':
            return l * r
    if op in ('div', 'mod'):
        left = _z3_expr(z3, expr['left'], env, defined)
        right = _z3_expr(z3, expr['right'], env, defined)
        if z3.is_bv_value(right) and right.as_long() == 0:
            raise ValueError(f'{op} divisor must not be zero')
        if defined is not None:
            defined.append(right != 0)
        return left / right if op == 'div' else left % right
    if op == 'overflow_add':
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        return z3.Or(z3.Not(z3.BVAddNoOverflow(l, r, True)), z3.Not(z3.BVAddNoUnderflow(l, r)))
    if op == 'overflow_sub':
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        return z3.Or(z3.Not(z3.BVSubNoOverflow(l, r)), z3.Not(z3.BVSubNoUnderflow(l, r, True)))
    if op == 'overflow_mul':
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        return z3.Or(z3.Not(z3.BVMulNoOverflow(l, r, True)), z3.Not(z3.BVMulNoUnderflow(l, r)))
    if op == 'overflow_div':
        l = _z3_expr(z3, expr['left'], env, defined)
        r = _z3_expr(z3, expr['right'], env, defined)
        if z3.is_bv_value(r) and r.as_long() == 0:
            raise ValueError('overflow_div divisor must not be zero')
        if defined is not None:
            defined.append(r != 0)
        return z3.Not(z3.BVSDivNoOverflow(l, r))
    raise ValueError(f'unsupported op: {op}')


def _model_value(z3, model, sym, ty: str):
    val = model.evaluate(sym, model_completion=True)
    if ty == 'bool':
        return bool(z3.is_true(val))
    try:
        n = val.as_signed_long()
    except Exception:
        n = val.as_long()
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
    defined: list[Any] = []
    prop_z3 = _z3_expr(z3, prop, env, defined)

    s = z3.Solver()
    s.set(timeout=MAX_SMT_TIMEOUT_MS)
    if defined:
        s.add(*defined)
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
# ---- U12-4 SMT-LIB2 export/provenance helpers (added) ----
import shutil as _shutil


def _smt_atom(value: Any, label: str) -> str:
    """Accept only a single SMT-LIB atom; never interpolate commands or lists."""
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:[A-Za-z_][A-Za-z0-9_.$-]*|-?[0-9]+|true|false)", value
    ):
        raise ValueError(f"{label} must be a single safe SMT-LIB atom")
    return value


def contract_to_smt2_bool(name: str, left: str, op: str, right: str) -> str:
    ops = {"eq": "=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}
    if op not in ops:
        raise ValueError("unsupported op")
    safe_name = _smt_atom(name, "name")
    safe_left = _smt_atom(left, "left")
    safe_right = _smt_atom(right, "right")
    return f"; contract {safe_name}\n(assert (not ({ops[op]} {safe_left} {safe_right})))\n(check-sat)\n"


def solver_provenance() -> dict[str, Any]:
    prov = {"solvers": []}
    for name in ["z3", "cvc5"]:
        path = _shutil.which(name)
        item: dict[str, Any] = {"name": name, "path": path}
        if path:
            try:
                p = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=2)
                item["version"] = (p.stdout or p.stderr).strip().splitlines()[:1]
            except Exception as e:
                item["version_error"] = str(e)
        prov["solvers"].append(item)
    return prov
