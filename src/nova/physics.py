"""Deterministic 2D physics/collision primitives (U10-4 slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Aabb:
    x: float
    y: float
    w: float
    h: float

    def validate(self) -> None:
        for v in (self.x, self.y, self.w, self.h):
            if not isinstance(v, (int, float)):
                raise ValueError('numeric required')
        if self.w < 0 or self.h < 0:
            raise ValueError('size must be non-negative')

    def intersects(self, other: 'Aabb') -> bool:
        self.validate(); other.validate()
        return not (self.x + self.w <= other.x or other.x + other.w <= self.x or
                    self.y + self.h <= other.y or other.y + other.h <= self.y)


def step_velocity(x: float, y: float, vx: float, vy: float, dt: float) -> tuple[float, float]:
    for v in (x, y, vx, vy, dt):
        if not isinstance(v, (int, float)):
            raise ValueError('numeric required')
    if dt < 0:
        raise ValueError('dt must be non-negative')
    return (x + vx * dt, y + vy * dt)


def clamp_position(x: float, y: float, min_x: float, min_y: float, max_x: float, max_y: float) -> tuple[float, float]:
    for name,v in [('x',x),('y',y),('min_x',min_x),('min_y',min_y),('max_x',max_x),('max_y',max_y)]:
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise TypeError(f'{name} must be number')
    if float(min_x) > float(max_x) or float(min_y) > float(max_y):
        raise ValueError('invalid bounds')
    nx = min(max(float(x), float(min_x)), float(max_x))
    ny = min(max(float(y), float(min_y)), float(max_y))
    return nx, ny

def grid_path(start: tuple[int,int], goal: tuple[int,int], blocked: set[tuple[int,int]], width: int, height: int) -> list[tuple[int,int]]:
    """Deterministic 4-neighborhood BFS path on a grid (U10-4 navigation slice)."""
    if width <= 0 or height <= 0:
        raise ValueError('grid size must be positive')
    for p in (start, goal):
        if not (0 <= p[0] < width and 0 <= p[1] < height):
            raise ValueError('point out of bounds')
    if start in blocked or goal in blocked:
        return []
    from collections import deque
    q = deque([start])
    prev = {start: None}
    dirs = [(1,0),(-1,0),(0,1),(0,-1)]  # deterministic order
    while q:
        cur = q.popleft()
        if cur == goal:
            break
        for dx,dy in dirs:
            nx,ny = cur[0]+dx, cur[1]+dy
            np = (nx,ny)
            if 0 <= nx < width and 0 <= ny < height and np not in blocked and np not in prev:
                prev[np] = cur
                q.append(np)
    if goal not in prev:
        return []
    path = []
    cur = goal
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return path
