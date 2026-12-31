from __future__ import annotations

from typing import Any


def chunked(items: list[Any], size: int) -> list[list[Any]]:
    if not isinstance(items, list):
        raise TypeError('list required')
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise ValueError('size must be positive int')
    return [items[i:i+size] for i in range(0, len(items), size)]


def windowed(items: list[Any], size: int) -> list[list[Any]]:
    if not isinstance(items, list):
        raise TypeError('list required')
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise ValueError('size must be positive int')
    if size > len(items):
        return []
    return [items[i:i+size] for i in range(0, len(items)-size+1)]
