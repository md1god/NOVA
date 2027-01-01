from __future__ import annotations
import hashlib, json
from itertools import product
from typing import Any

from nova.certificates import FiniteCertificate

MAX_CASES = 10000
I32_MIN = -(2**31)
I32_MAX = 2**31 - 1


def _check_i32(v: int) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or v < I32_MIN or v > I32_MAX:
        raise OverflowError('i32 overflow')
    return v


def _domains(vars_spec: dict) -> list[tuple[str, list[Any]]]:
    out = []
    for name, spec in vars_spec.items():
        t = spec['type']
        if t == 'bool':
            vals = [False, True]
        elif t == 'i32_range':
            lo, hi = int(spec['min']), int(spec['max'])
            _check_i32(lo); _check_i32(hi)
            if hi < lo or (hi - lo + 1) > MAX_CASES:
                raise ValueError('range too large or invalid')
            vals = list(range(lo, hi + 1))
        elif t == 'enum':
            vals = list(spec['values'])
            if not vals:
                raise ValueError('empty enum domain')
        else:
            raise ValueError(f'unsupported type: {t}')
        out.append((name, vals))
    return out


def _eval(expr: Any, env: dict[str, Any]) -> Any:
    if isinstance(expr, dict) and 'var' in expr:
        return env[expr['var']]
    if isinstance(expr, dict) and 'const' in expr:
        v = expr['const']
        if isinstance(v, int) and not isinstance(v, bool):
            return _check_i32(v)
        return v
    if not isinstance(expr, dict) or 'op' not in expr:
        raise ValueError('invalid expr')
    op = expr['op']
    if op == 'not':
        return not bool(_eval(expr['arg'], env))
    if op in ('and','or'):
        vals = [bool(_eval(a, env)) for a in expr['args']]
        return all(vals) if op == 'and' else any(vals)
    if op == 'implies':
        return (not bool(_eval(expr['left'], env))) or bool(_eval(expr['right'], env))
    if op in ('eq','ne','lt','le','gt','ge'):
        l, r = _eval(expr['left'], env), _eval(expr['right'], env)
        return {'eq':l==r,'ne':l!=r,'lt':l<r,'le':l<=r,'gt':l>r,'ge':l>=r}[op]
    if op in ('add','sub','mul'):
        l, r = int(_eval(expr['left'], env)), int(_eval(expr['right'], env))
        v = {'add':l+r,'sub':l-r,'mul':l*r}[op]
        return _check_i32(v)
    raise ValueError(f'unsupported op: {op}')


def certify(spec: dict) -> dict:
    if spec.get('format') != 'nova.cert/0.1':
        raise ValueError('unsupported format')
    domains = _domains(spec['vars'])
    if not domains:
        raise ValueError('empty domain')
    names = [n for n,_ in domains]
    lists = [v for _,v in domains]
    total = 1
    for l in lists:
        total *= len(l)
        if total > MAX_CASES:
            raise ValueError('domain too large')
    if total <= 0:
        raise ValueError('empty domain')
    prop = spec['property']
    checked = 0
    for values in product(*lists):
        env = dict(zip(names, values))
        checked += 1
        ok = bool(_eval(prop, env))
        if not ok:
            # reuse existing certificate model
            FiniteCertificate(kind='counterexample', property_name=str(spec.get('name','property')), domain_size=total, witness=env).validate()
            cex = {'format':'nova.counterexample/0.1','property':prop,'assignment':env,'checked':checked,'total':total}
            canon = json.dumps(cex, sort_keys=True, separators=(',',':')).encode()
            cex['digest'] = hashlib.sha256(canon).hexdigest()
            return cex
    FiniteCertificate(kind='exhaustive', property_name=str(spec.get('name','property')), domain_size=total, witness=None).validate()
    cert = {'format':'nova.certificate/0.1','property':prop,'vars':spec['vars'],'checked':checked,'total':total,'result':'pass'}
    canon = json.dumps(cert, sort_keys=True, separators=(',',':')).encode()
    cert['digest'] = hashlib.sha256(canon).hexdigest()
    return cert
