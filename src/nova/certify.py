from __future__ import annotations
import hashlib, json
from itertools import product
from typing import Any

MAX_CASES = 10000

def _domains(vars_spec: dict) -> list[tuple[str, list[Any]]]:
    out = []
    for name, spec in vars_spec.items():
        t = spec['type']
        if t == 'bool':
            vals = [False, True]
        elif t == 'i32_range':
            lo, hi = int(spec['min']), int(spec['max'])
            if hi < lo or (hi - lo + 1) > MAX_CASES:
                raise ValueError('range too large or invalid')
            vals = list(range(lo, hi + 1))
        elif t == 'enum':
            vals = list(spec['values'])
        else:
            raise ValueError(f'unsupported type: {t}')
        out.append((name, vals))
    return out

def _eval(expr: Any, env: dict[str, Any]) -> Any:
    if isinstance(expr, dict) and 'var' in expr:
        return env[expr['var']]
    if isinstance(expr, dict) and 'const' in expr:
        return expr['const']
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
        return {'add':l+r,'sub':l-r,'mul':l*r}[op]
    raise ValueError(f'unsupported op: {op}')


def certify(spec: dict) -> dict:
    if spec.get('format') != 'nova.cert/0.1':
        raise ValueError('unsupported format')
    domains = _domains(spec['vars'])
    names = [n for n,_ in domains]
    lists = [v for _,v in domains]
    total = 1
    for l in lists:
        total *= len(l)
        if total > MAX_CASES:
            raise ValueError('domain too large')
    prop = spec['property']
    checked = 0
    for values in product(*lists):
        env = dict(zip(names, values))
        checked += 1
        ok = bool(_eval(prop, env))
        if not ok:
            cex = {'format':'nova.counterexample/0.1','property':prop,'assignment':env,'checked':checked,'total':total}
            canon = json.dumps(cex, sort_keys=True, separators=(',',':')).encode()
            cex['digest'] = hashlib.sha256(canon).hexdigest()
            return cex
    cert = {'format':'nova.certificate/0.1','property':prop,'vars':spec['vars'],'checked':checked,'total':total,'result':'pass'}
    canon = json.dumps(cert, sort_keys=True, separators=(',',':')).encode()
    cert['digest'] = hashlib.sha256(canon).hexdigest()
    return cert
