"""Platform/stdlib APIs slice (U5-2): networking, async, concurrency, database interfaces, platform APIs."""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import platform
import socket
import sqlite3
import threading
import time
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable


# --- networking (loopback TCP/HTTP) ---
def tcp_echo_roundtrip(message: bytes, host: str = "127.0.0.1") -> bytes:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind((host, 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    got: dict[str, bytes] = {}

    def server():
        conn, _ = srv.accept()
        with conn:
            got["data"] = conn.recv(4096)
            conn.sendall(got["data"])

    t = threading.Thread(target=server, daemon=True)
    t.start()
    with socket.create_connection((host, port), timeout=2) as c:
        c.sendall(message)
        out = c.recv(4096)
    t.join(timeout=2)
    srv.close()
    return out


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = json.dumps({"ok": True, "path": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


def http_get_json(host: str = "127.0.0.1", path: str = "/ping") -> dict[str, Any]:
    server = ThreadingHTTPServer((host, 0), _Handler)
    port = server.server_port
    t = threading.Thread(target=server.handle_request, daemon=True)
    t.start()
    conn = HTTPConnection(host, port, timeout=2)
    conn.request("GET", path)
    resp = conn.getresponse()
    data = json.loads(resp.read().decode())
    conn.close()
    server.server_close()
    t.join(timeout=2)
    return {"status": resp.status, "body": data}


# --- async / concurrency ---
async def async_map(func: Callable[[Any], Any], items: list[Any]) -> list[Any]:
    loop = asyncio.get_running_loop()
    results = []
    for item in items:
        results.append(await loop.run_in_executor(None, func, item))
    return results


def run_async_map(func: Callable[[Any], Any], items: list[Any]) -> list[Any]:
    return asyncio.run(async_map(func, items))


def concurrent_map(func: Callable[[Any], Any], items: list[Any], max_workers: int = 2) -> list[Any]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        return list(ex.map(func, items))


# --- database interface (sqlite3) ---
def db_put_get(db_path: str, key: str, value: str) -> str | None:
    con = sqlite3.connect(db_path)
    try:
        cur = con.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        cur.execute("INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (key, value))
        con.commit()
        cur.execute("SELECT v FROM kv WHERE k=?", (key,))
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        con.close()


def db_roundtrip(db_path: str) -> dict[str, Any]:
    value = db_put_get(db_path, "hello", "world")
    return {"ok": True, "value": value}


# --- platform APIs ---
def platform_info() -> dict[str, Any]:
    return {
        "os": platform.system(),
        "python": platform.python_version(),
        "cwd": os.getcwd(),
        "pid": os.getpid(),
        "time": int(time.time()),
    }


def stable_platform_info() -> dict[str, Any]:
    """Deterministic platform identity safe for Core ops and receipt replay."""
    return {
        "os": platform.system(),
        "python": platform.python_version(),
        "machine": platform.machine(),
    }


def fs_roundtrip(path: str, content: str) -> dict[str, Any]:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {"exists": p.exists(), "content": p.read_text(encoding="utf-8"), "size": p.stat().st_size}