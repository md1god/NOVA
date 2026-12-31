"""Bounded stdio JSON-RPC/LSP diagnostics server for NOVA Text v0.1.

Supported surface: initialize, shutdown, didOpen, full-text didChange and didClose.
Diagnostics use the canonical parser and Core validator. This is an experimental
diagnostic server, not a full workspace/indexing LSP.
"""
from __future__ import annotations
from .text import parse_text

import json
import sys
from typing import Any, BinaryIO

from .linter import lint_text

MAX_MESSAGE_BYTES = 16 * 1024 * 1024
MAX_HEADER_BYTES = 8 * 1024
MAX_HEADER_COUNT = 32
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
MAX_TOTAL_DOCUMENT_BYTES = 32 * 1024 * 1024
MAX_OPEN_DOCUMENTS = 128
MAX_DOCUMENT_URI_BYTES = 4096
MAX_JSON_NESTING = 128


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON member {key!r}")
        value[key] = item
    return value


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON numeric constant {value!r}")


def _error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _publish(uri: str, diagnostics: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "method": "textDocument/publishDiagnostics",
        "params": {"uri": uri, "diagnostics": diagnostics},
    }


def _document_diagnostic(code: str, message: str) -> dict[str, Any]:
    return {
        "range": {
            "start": {"line": 0, "character": 0},
            "end": {"line": 0, "character": 1},
        },
        "severity": 1,
        "code": code,
        "source": "nova",
        "message": message,
    }


def _validate_json_nesting(payload: str) -> None:
    """Reject excessive structural JSON depth before the decoder allocates objects.

    Brackets inside quoted strings are ignored and backslash escapes are handled
    explicitly, so the guard measures structure rather than the raw character count.
    """
    stack: list[str] = []
    in_string = False
    escaped = False
    for char in payload:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            stack.append("}")
        elif char == "[":
            stack.append("]")
        elif char in "}]":
            if stack and stack[-1] == char:
                stack.pop()
        if len(stack) > MAX_JSON_NESTING:
            raise ValueError("NOVA LSP JSON nesting exceeds the configured limit")


def read_message(stream: BinaryIO) -> dict[str, Any] | None:
    """Read one bounded Content-Length framed JSON-RPC message."""
    headers: dict[str, str] = {}
    header_bytes = 0
    header_count = 0
    while True:
        remaining_header_budget = MAX_HEADER_BYTES + 1 - header_bytes
        line = stream.readline(max(1, remaining_header_budget))
        if not line:
            if not headers:
                return None
            raise ValueError("truncated NOVA LSP headers")
        header_bytes += len(line)
        if header_bytes > MAX_HEADER_BYTES:
            raise ValueError("NOVA LSP headers exceed the configured size limit")
        if line in (b"\r\n", b"\n"):
            break
        header_count += 1
        if header_count > MAX_HEADER_COUNT:
            raise ValueError("NOVA LSP header count exceeds the configured limit")
        try:
            name, value = line.decode("ascii").split(":", 1)
        except (UnicodeDecodeError, ValueError):
            raise ValueError("malformed NOVA LSP header") from None
        key = name.strip().lower()
        if not key or key in headers:
            raise ValueError("NOVA LSP headers must have unique non-empty names")
        headers[key] = value.strip()

    raw_length = headers.get("content-length")
    if raw_length is None or not raw_length.isascii() or not raw_length.isdecimal():
        raise ValueError("NOVA LSP message requires a decimal Content-Length")
    if len(raw_length) > len(str(MAX_MESSAGE_BYTES)):
        raise ValueError("NOVA LSP message exceeds the configured size limit")
    length = int(raw_length)
    if length < 0 or length > MAX_MESSAGE_BYTES:
        raise ValueError("NOVA LSP message exceeds the configured size limit")

    chunks: list[bytes] = []
    remaining = length
    while remaining:
        chunk = stream.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    if remaining:
        raise ValueError("truncated NOVA LSP message body")
    payload = b"".join(chunks)
    decoded = payload.decode("utf-8")
    _validate_json_nesting(decoded)
    try:
        value = json.loads(
            decoded,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    except RecursionError:
        raise ValueError("NOVA LSP JSON nesting exceeds the parser limit") from None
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
        "range": {
            "start": {"line": line - 1, "character": 0},
            "end": {"line": line - 1, "character": 1},
        },
        "severity": 1 if value.severity == "error" else 2,
        "code": value.code,
        "source": "nova",
        "message": value.message,
    }


def _valid_uri(uri: Any) -> bool:
    if not isinstance(uri, str) or not uri or "\x00" in uri:
        return False
    try:
        return len(uri.encode("utf-8")) <= MAX_DOCUMENT_URI_BYTES
    except UnicodeEncodeError:
        return False


def _store_document(uri: str, text: Any, documents: dict[str, str]) -> list[dict[str, Any]]:
    """Store a full-sync document only when per-document and aggregate limits pass."""
    if not isinstance(text, str):
        documents.pop(uri, None)
        return [_document_diagnostic("nova.invalidDocument", "Document text must be a string.")]
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        documents.pop(uri, None)
        return [_document_diagnostic("nova.invalidDocument", "Document contains invalid Unicode.")]
    if size > MAX_DOCUMENT_BYTES:
        documents.pop(uri, None)
        return [_document_diagnostic(
            "nova.documentTooLarge",
            f"Document is {size} UTF-8 bytes; the limit is {MAX_DOCUMENT_BYTES}.",
        )]

    existing_size = 0
    total_size = 0
    for current_uri, current_text in documents.items():
        try:
            current_size = len(current_text.encode("utf-8"))
        except UnicodeEncodeError:
            current_size = MAX_DOCUMENT_BYTES + 1
        total_size += current_size
        if current_uri == uri:
            existing_size = current_size

    if uri not in documents and len(documents) >= MAX_OPEN_DOCUMENTS:
        return [_document_diagnostic(
            "nova.tooManyOpenDocuments",
            f"Open document count exceeds the limit of {MAX_OPEN_DOCUMENTS}.",
        )]
    new_total = total_size - existing_size + size
    if new_total > MAX_TOTAL_DOCUMENT_BYTES:
        documents.pop(uri, None)
        return [_document_diagnostic(
            "nova.documentMemoryLimit",
            f"Open documents would use {new_total} UTF-8 bytes; the limit is {MAX_TOTAL_DOCUMENT_BYTES}.",
        )]
    documents[uri] = text
    return [_diagnostic(item) for item in lint_text(text)]


def process_message(
    message: dict[str, Any],
    documents: dict[str, str],
) -> tuple[list[dict[str, Any]], bool]:
    """Process one JSON-RPC message; return outbound messages and stop flag."""
    if not isinstance(message, dict):
        return ([], False)
    method = message.get("method")
    has_id = "id" in message
    request_id = message.get("id")
    # JSON-RPC request IDs are strings or integers (never booleans, floats,
    # arrays, objects, or null). Reject malformed IDs before dispatch so they
    # cannot be echoed into responses or confused with notifications.
    if has_id and (
        request_id is None
        or isinstance(request_id, bool)
        or not isinstance(request_id, (str, int))
    ):
        return ([_error_response(None, -32600, "Invalid JSON-RPC request id.")], False)
    if not isinstance(method, str):
        if has_id:
            return ([_error_response(request_id, -32600, "Invalid JSON-RPC request.")], False)
        return ([], False)

    params = message.get("params", {})
    if not isinstance(params, dict):
        if has_id:
            return ([_error_response(request_id, -32602, "LSP method params must be an object.")], False)
        return ([], False)

    if method == "initialize":
        return ([{
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "capabilities": {
                    "textDocumentSync": {"openClose": True, "change": 1},
                },
                "serverInfo": {"name": "nova-lsp", "version": "0.1.0-experimental"},
            },
        }], False)

    if method == "shutdown":
        return ([{"jsonrpc": "2.0", "id": request_id, "result": None}], False)

    if method == "exit":
        return ([], True)

    if method in ("textDocument/didOpen", "textDocument/didChange"):
        document = params.get("textDocument", {})
        uri = document.get("uri") if isinstance(document, dict) else None
        if not _valid_uri(uri):
            return ([], False)

        if method.endswith("didOpen"):
            text = document.get("text")
        else:
            changes = params.get("contentChanges", [])
            last_change = changes[-1] if isinstance(changes, list) and changes else None
            text = last_change.get("text") if isinstance(last_change, dict) else None
        diagnostics = _store_document(uri, text, documents)
        return ([_publish(uri, diagnostics)], False)

    if method == "textDocument/didClose":
        document = params.get("textDocument", {})
        uri = document.get("uri") if isinstance(document, dict) else None
        if _valid_uri(uri):
            documents.pop(uri, None)
            return ([_publish(uri, [])], False)
        return ([], False)

    if has_id:
        return ([_error_response(request_id, -32601, f"Method not found: {method}")], False)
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


def diagnose_text(source: str, *, uri: str = '<memory>') -> dict:
    """Minimal diagnostics helper (U7-2 slice)."""
    diags = []
    try:
        parse_text(source)
    except Exception as e:
        msg = str(e)
        line = 1
        import re
        m = re.search(r'[Ll]ine\s+(\d+)', msg)
        if m:
            line = int(m.group(1))
        diags.append({
            'range': {'start': {'line': max(line-1,0), 'character': 0}, 'end': {'line': max(line-1,0), 'character': 1}},
            'severity': 1,
            'message': msg,
            'source': 'nova',
        })
    return {'uri': uri, 'diagnostics': diags}
