"""Web service API contracts (U7-4).

Declarative descriptors for HTTP/WebSocket/server/database adapters.
No network is performed by this module.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HttpRoute:
    method: str
    path: str
    handler: str
    capability: str = "net:http"


@dataclass(frozen=True)
class WebSocketEndpoint:
    path: str
    handler: str
    capability: str = "net:websocket"


@dataclass(frozen=True)
class DbAdapter:
    name: str
    kind: str  # sqlite|postgres|mysql
    capability: str = "db:readwrite"


@dataclass(frozen=True)
class ServiceSpec:
    name: str
    routes: tuple[HttpRoute, ...] = ()
    websockets: tuple[WebSocketEndpoint, ...] = ()
    databases: tuple[DbAdapter, ...] = ()

    def validate(self) -> None:
        if not self.name:
            raise ValueError("name required")
        for r in self.routes:
            if r.method not in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
                raise ValueError("invalid method")
            if not r.path.startswith("/"):
                raise ValueError("path must start with /")
        for ws in self.websockets:
            if not ws.path.startswith("/"):
                raise ValueError("ws path must start with /")
        for db in self.databases:
            if db.kind not in {"sqlite", "postgres", "mysql"}:
                raise ValueError("unsupported db kind")
