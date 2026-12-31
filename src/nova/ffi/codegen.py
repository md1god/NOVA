from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class FnSig:
    name: str
    ret: str
    args: tuple[tuple[str,str], ...]

def c_header(sig: FnSig) -> str:
    if not sig.name.replace('_','').isalnum(): raise ValueError('bad name')
    args=', '.join(f'{t} {n}' for n,t in sig.args) or 'void'
    return f'{sig.ret} {sig.name}({args});'
