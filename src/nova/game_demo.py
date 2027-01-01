"""Minimal deterministic 2D game demo logic (U10-6 slice)."""
from __future__ import annotations

def step_paddle(x: int, velocity: int, width: int = 20, min_x: int = 0, max_x: int = 100) -> int:
    nx = x + velocity
    if nx < min_x: nx = min_x
    if nx + width > max_x: nx = max_x - width
    return nx
