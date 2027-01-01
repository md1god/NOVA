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
    srv.settimeout(2)
    try:
        srv.bind((host, 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        got: dict[str, bytes] = {}

        def server():
            try:
                conn, _ = srv.accept()
                with conn:
                    got["data"] = conn.recv(4096)
                    conn.sendall(got["data"])
            except OSError:
                return

        t = threading.Thread(target=server, daemon=True)
        t.start()
        try:
            with socket.create_connection((host, port), timeout=2) as client:
                client.sendall(message)
                out = client.recv(4096)
            t.join(timeout=2)
            return out
        finally:
            srv.close()
            t.join(timeout=2)
    except BaseException:
        srv.close()
        raise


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
    server.timeout = 2
    port = server.server_port
    t = threading.Thread(target=server.handle_request, daemon=True)
    conn = None
    t.start()
    try:
        conn = HTTPConnection(host, port, timeout=2)
        conn.request("GET", path)
        resp = conn.getresponse()
        data = json.loads(resp.read().decode())
        return {"status": resp.status, "body": data}
    finally:
        if conn is not None:
            conn.close()
        server.server_close()
        t.join(timeout=2)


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
def db_put_get_fd(db_fd: int, key: str, value: str) -> str | None:
    """Run a SQLite roundtrip against a pinned descriptor with no pathname sidecars."""
    descriptor_directory = next(
        (candidate for candidate in ("/proc/self/fd", "/dev/fd")
         if os.path.isdir(candidate)),
        None,
    )
    if descriptor_directory is None:
        raise OSError("descriptor-backed SQLite is unavailable on this host")
    connection = sqlite3.connect(f"{descriptor_directory}/{db_fd}", timeout=2)
    try:
        # Memory journaling prevents SQLite from creating path-based -journal/-wal/-shm
        # files that would escape the descriptor-relative no-follow checks.
        connection.execute("PRAGMA journal_mode=MEMORY")
        connection.execute("PRAGMA synchronous=FULL")
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        cursor.execute("INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (key, value))
        connection.commit()
        cursor.execute("SELECT v FROM kv WHERE k=?", (key,))
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        connection.close()


def db_put_get(db_path: str, key: str, value: str) -> str | None:
    connection = sqlite3.connect(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        cursor.execute("INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (key, value))
        connection.commit()
        cursor.execute("SELECT v FROM kv WHERE k=?", (key,))
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        connection.close()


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