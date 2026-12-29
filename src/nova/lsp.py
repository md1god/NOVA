"""Small stdio Language Server Protocol adapter for NOVA Text v0.1.

Supported surface: initialize, shutdown, didOpen, full-text didChange and didClose.
Diagnostics use the same parser and semantic validator used by execution. This is an
experimental diagnostic server, not a full workspace/indexing LSP.
"""
from __future__ import annotations
import json
import sys
from typing import BinaryIO, Any

from .linter import lint_text

MAX_MESSAGE_BYTES = 16 * 1024 * 1024


def read_message(stream: BinaryIO) -> dict[str, Any] | None:
    """Read one bounded Content-Length framed JSON-RPC message."""
    headers: dict[str, str] = {}
    while True:
        line = stream.readline()
        if not line:
            if not headers:
                return None
            raise ValueError("truncated NOVA LSP headers")
        if line in (b"\r\n", b"\n"):
            break
        try:
            name, value = line.decode("ascii").split(":", 1)
        except (UnicodeDecodeError, ValueError):
            raise ValueError("malformed NOVA LSP header") from None
        headers[name.strip().lower()] = value.strip()
    raw_length = headers.get("content-length")
    if raw_length is None or not raw_length.isdecimal():
        raise ValueError("NOVA LSP message requires a decimal Content-Length")
    length = int(raw_length)
    if length < 0 or length > MAX_MESSAGE_BYTES:
        raise ValueError("NOVA LSP message exceeds the configured size limit")
    payload = stream.read(length)
    if len(payload) != length:
        raise ValueError("truncated NOVA LSP message body")
    value = json.loads(payload.decode("utf-8"))
    if not isinstance(value, dict) or value.get("jsonrpc") != "2.0":
        raise ValueError("NOVA LSP message must be a JSON-RPC 2.0 object")
    return value


def write_message(stream: BinaryIO, message: dict[str, Any]) -> None:
    payload = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_MESSAGE_BYTES:
        raise ValueError("NOVA LSP response exceeds the configured size limit")
    stream.write(f"Content-Length: {len(payload)}\r\n\r\n".encode("ascii"))
    stream.write(payload)
    stream.flush()


def _diagnostic(value: Any) -> dict[str, Any]:
    line = max(1, int(value.line))
    return {
        "range": {"start": {"line": line - 1, "character": 0},
                  "end": {"line": line - 1, "character": 1}},
        "severity": 1 if value.severity == "error" else 2,
        "code": value.code, "source": "nova", "message": value.message,
    }


def process_message(message: dict[str, Any], documents: dict[str, str]) -> tuple[list[dict[str, Any]], bool]:
    """Process one JSON-RPC message; return outbound messages and stop flag."""
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}
    if method == "initialize":
        return ([{"jsonrpc": "2.0", "id": request_id, "result": {
            "capabilities": {"textDocumentSync": {"openClose": True, "change": 1}},
            "serverInfo": {"name": "nova-lsp", "version": "0.1.0-experimental"},
        }}], False)
    if method == "shutdown":
        return ([{"jsonrpc": "2.0", "id": request_id, "result": None}], False)
    if method == "exit":
        return ([], True)
    if method in ("textDocument/didOpen", "textDocument/didChange"):
        document = params.get("textDocument", {})
        uri = document.get("uri") if isinstance(document, dict) else None
        if not isinstance(uri, str):
            return ([], False)
        if method.endswith("didOpen"):
            text = document.get("text")
        else:
            changes = params.get("contentChanges", [])
            text = changes[-1].get("text") if isinstance(changes, list) and changes else None
        if not isinstance(text, str):
            return ([], False)
        documents[uri] = text
        diagnostics = [_diagnostic(item) for item in lint_text(text)]
        return ([{"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
                  "params": {"uri": uri, "diagnostics": diagnostics}}], False)
    if method == "textDocument/didClose":
        document = params.get("textDocument", {})
        uri = document.get("uri") if isinstance(document, dict) else None
        if isinstance(uri, str):
            documents.pop(uri, None)
            return ([{"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
                      "params": {"uri": uri, "diagnostics": []}}], False)
        return ([], False)
    if request_id is not None:
        return ([{"jsonrpc": "2.0", "id": request_id,
                  "error": {"code": -32601, "message": f"Method not found: {method}"}}], False)
    return ([], False)


def serve(reader: BinaryIO, writer: BinaryIO) -> int:
    documents: dict[str, str] = {}
    while True:
        message = read_message(reader)
        if message is None:
            return 0
        outbound, stop = process_message(message, documents)
        for item in outbound:
            write_message(writer, item)
        if stop:
            return 0


def main() -> int:
    try:
        return serve(sys.stdin.buffer, sys.stdout.buffer)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
        print(f"nova-lsp: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
