"""Network interface contracts (U5-2 slice, no real I/O)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    body: bytes = b''

    def validate(self) -> None:
        if self.method not in ('GET','POST','PUT','DELETE'):
            raise ValueError('unsupported method')
        if not (self.url.startswith('https://') or self.url.startswith('http://')):
            raise ValueError('url must be http(s)')
        if not isinstance(self.body, (bytes, bytearray)):
            raise ValueError('body must be bytes')
