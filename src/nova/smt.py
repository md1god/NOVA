from __future__ import annotations
from dataclasses import dataclass
from typing import Callable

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
        a,b = z3.BitVecs('a b', 32)
        s = z3.Solver()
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
            if s < -(2**31) or s > 2**31-1:
                return SmtResult('sat', {'a': a, 'b': b}, prov)
    return SmtResult('unknown', None, prov)


def check_bool_not_involution() -> SmtResult:
    '''Selected contract: not(not(x)) == x for all bool. unsat means no counterexample.'''
    prov = provenance()
    if prov.mode == 'z3':
        import z3  # type: ignore
        x = z3.Bool('x')
        s = z3.Solver()
        s.add(z3.Not(z3.Not(z3.Not(x)) == z3.Not(x)))  # look for counterexample to involution
        r = s.check()
        if r == z3.sat:
            m=s.model(); return SmtResult('sat', {'x': bool(m.eval(x))}, prov)
        if r == z3.unsat: return SmtResult('unsat', None, prov)
        return SmtResult('unknown', None, prov)
    # bounded exhaustive for bool
    for x in (False, True):
        if (not (not x)) != x:
            return SmtResult('sat', {'x': x}, prov)
    return SmtResult('unsat', None, prov)
