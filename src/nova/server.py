"""Opt-in localhost HTTP bridge for the NOVA reference interpreter.

Run with: NOVA_BRIDGE_TOKEN='<random secret>' nova-serve
Bind is loopback-only. Configure CORS with NOVA_ALLOWED_ORIGINS as a comma-separated
exact-origin allowlist (for example, https://your-explorer.example). No wildcard.
This is a local development bridge, not a production network service.
"""
from __future__ import annotations

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .core import NovaError, execute_module

MAX_BODY_BYTES = 1_048_576
SOCKET_TIMEOUT_SECONDS = 10
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


def _host_allowed(host_header: str | None) -> bool:
    """Reject DNS-rebinding requests: the Host header must name a loopback host."""
    if not host_header:
        return False
    host = host_header.strip().lower()
    if host.startswith("["):
        host = host.split("]", 1)[0] + "]"
    else:
        host = host.rsplit(":", 1)[0] if ":" in host else host
    return host in LOOPBACK_HOSTS


def _allowed_origins() -> set[str]:
    return {
        item.strip().rstrip("/")
        for item in os.environ.get("NOVA_ALLOWED_ORIGINS", "").split(",")
        if item.strip()
    }


def make_handler(token: str, origins: set[str]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "NOVA-LocalBridge/0.1"
        timeout = SOCKET_TIMEOUT_SECONDS  # drop stalled clients instead of holding a thread forever

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            origin = self.headers.get("Origin")
            if origin and origin.rstrip("/") in origins:
                self.send_header("Access-Control-Allow-Origin", origin.rstrip("/"))
                self.send_header("Vary", "Origin")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _origin_allowed(self) -> bool:
            origin = self.headers.get("Origin")
            return origin is None or origin.rstrip("/") in origins

        def _authorized(self) -> bool:
            supplied = self.headers.get("Authorization", "")
            expected = "Bearer " + token
            return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))

        def do_OPTIONS(self) -> None:
            if not _host_allowed(self.headers.get("Host")):
                self._json(403, {"error": "host_not_allowed"})
                return
            origin = self.headers.get("Origin", "").rstrip("/")
            if origin not in origins:
                self._json(403, {"error": "origin_not_allowed"})
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "300")
            self.end_headers()

        def do_GET(self) -> None:
            if not _host_allowed(self.headers.get("Host")):
                self._json(403, {"error": "host_not_allowed"})
                return
            if urlparse(self.path).path != "/health":
                self._json(404, {"error": "not_found"})
                return
            if not self._origin_allowed():
                self._json(403, {"error": "origin_not_allowed"})
                return
            if not self._authorized():
                self._json(401, {"error": "unauthorized"})
                return
            self._json(200, {"ok": True, "service": "nova-reference-interpreter", "version": "0.1"})

        def do_POST(self) -> None:
            if not _host_allowed(self.headers.get("Host")):
                self._json(403, {"error": "host_not_allowed"})
                return
            if urlparse(self.path).path != "/v1/run":
                self._json(404, {"error": "not_found"})
                return
            if not self._origin_allowed():
                self._json(403, {"error": "origin_not_allowed"})
                return
            if not self._authorized():
                self._json(401, {"error": "unauthorized"})
                return
            if self.headers.get_content_type() != "application/json":
                self._json(415, {"error": "content_type_must_be_application_json"})
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._json(411, {"error": "content_length_required"})
                return
            if length < 1 or length > MAX_BODY_BYTES:
                self._json(413, {"error": "request_size_out_of_range", "maxBytes": MAX_BODY_BYTES})
                return
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    self._json(400, {"error": "incomplete_request"})
                    return
                try:
                    request = json.loads(raw.decode("utf-8"))
                except (ValueError, RecursionError) as exc:  # bad JSON, absurd integers, or deep nesting
                    self._json(400, {"error": "invalid_json", "detail": str(exc)[:300]})
                    return
                if not isinstance(request, dict) or not isinstance(request.get("module"), dict):
                    self._json(400, {"error": "module_object_required"})
                    return
                graph = request.get("graph")
                if graph is not None and not isinstance(graph, str):
                    self._json(400, {"error": "graph_must_be_string"})
                    return
                inputs = request.get("inputs")
                if inputs is not None and not isinstance(inputs, dict):
                    self._json(400, {"error": "inputs_must_be_object"})
                    return
                result = execute_module(request["module"], graph, None, inputs)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._json(400, {"error": "invalid_json", "detail": str(exc)[:300]})
                return
            except NovaError as exc:
                self._json(422, {"error": "nova_validation_or_execution_error", "detail": str(exc)[:500]})
                return
            except Exception:
                self._json(500, {"error": "internal_error"})
                return
            self._json(200, {"ok": True, "result": result})

        def log_message(self, fmt: str, *args: Any) -> None:
            # Avoid logging request bodies, authorization headers, or user data.
            super().log_message(fmt, *args)

    return Handler


def serve() -> None:
    token = os.environ.get("NOVA_BRIDGE_TOKEN", "")
    if len(token) < 32:
        raise SystemExit("Set NOVA_BRIDGE_TOKEN to a random secret of at least 32 characters.")
    origins = _allowed_origins()
    host = "127.0.0.1"
    port = int(os.environ.get("NOVA_BRIDGE_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), make_handler(token, origins))
    server.daemon_threads = True
    print(f"NOVA local bridge listening on http://{host}:{port}")
    print("CORS origins: " + (", ".join(sorted(origins)) if origins else "(none; same-origin requests only)"))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
