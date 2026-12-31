from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Keyframe:
    t: float
    value: float

def sample_linear(frames: list[Keyframe], t: float) -> float:
    if not frames: raise ValueError('frames required')
    fs = sorted(frames, key=lambda k: k.t)
    if t <= fs[0].t: return fs[0].value
    if t >= fs[-1].t: return fs[-1].value
    for a,b in zip(fs, fs[1:]):
        if a.t <= t <= b.t:
            if b.t == a.t: return b.value
            alpha = (t - a.t) / (b.t - a.t)
            return a.value + (b.value - a.value) * alpha
    return fs[-1].value
