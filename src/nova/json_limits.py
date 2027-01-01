"""Lexical resource limits for untrusted JSON text before object construction."""
from __future__ import annotations

from .errors import NovaError

MAX_JSON_TOKENS = 500_000
MAX_JSON_DEPTH = 128
MAX_JSON_CHARS = 16 * 1024 * 1024


def preflight_json_tokens(text: str, where: str = "JSON document") -> None:
    """Bound JSON value/token count before json.loads constructs Python objects."""
    if not isinstance(text, str):
        raise NovaError(f"{where} input must be text.")
    length = len(text)
    if length > MAX_JSON_CHARS:
        raise NovaError(
            f"{where} exceeds maximum JSON text length {MAX_JSON_CHARS}."
        )
    tokens = 0
    depth = 0
    index = 0
    whitespace = " \t\r\n"
    delimiters = whitespace + ",:]}"

    while index < length:
        char = text[index]
        if char in "]}":
            depth = max(0, depth - 1)
            index += 1
            continue
        if char in delimiters:
            index += 1
            continue

        tokens += 1
        if char == '"':
            index += 1
            while index < length:
                current = text[index]
                if current == "\\":
                    # Skip the escaped character; malformed escapes remain json.loads' job.
                    index += 2
                elif current == '"':
                    index += 1
                    break
                else:
                    index += 1
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise NovaError(
                    f"{where} exceeds maximum JSON nesting depth {MAX_JSON_DEPTH}."
                )
            index += 1
        else:
            while index < length and text[index] not in delimiters:
                index += 1

        if tokens > MAX_JSON_TOKENS:
            raise NovaError(
                f"{where} exceeds maximum JSON token count {MAX_JSON_TOKENS}."
            )
