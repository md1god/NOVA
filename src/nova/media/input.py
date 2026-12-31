from __future__ import annotations
class InputState:
    def __init__(self):
        self._down: set[str] = set()
        self._pressed: set[str] = set()
        self._released: set[str] = set()
    def begin_frame(self):
        self._pressed.clear(); self._released.clear()
    def key_down(self, key: str):
        k=str(key)
        if k not in self._down:
            self._down.add(k); self._pressed.add(k)
    def key_up(self, key: str):
        k=str(key)
        if k in self._down:
            self._down.remove(k); self._released.add(k)
    def is_down(self, key: str) -> bool: return str(key) in self._down
    def was_pressed(self, key: str) -> bool: return str(key) in self._pressed
    def was_released(self, key: str) -> bool: return str(key) in self._released
