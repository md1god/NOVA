"""Bounded, deterministic text token and n-gram frequency primitives.

These helpers are deliberately separate from the Core registry. The Core
operations wrap their output in the versioned JSON contract below; no generic
map or token-list Core type is implied.
"""
from __future__ import annotations

import json
from io import StringIO
from collections import Counter
from typing import Any, Callable, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

TOKEN_FREQUENCY_OP = "core.text.token.frequency"
NGRAM_FREQUENCY_OP = "core.text.ngram.frequency"
TEXT_FREQUENCY_OPS = {TOKEN_FREQUENCY_OP, NGRAM_FREQUENCY_OP}

TOKENIZER_VERSION = "whitespace_1"
NORMALIZATION_NONE = "none"
NORMALIZATION_ARABIC_1 = "arabic_1"
RESULT_FORMAT = "nova.text-frequency/0.1"

MAX_TEXT_BYTES = 16 * 1024 * 1024
MAX_FREQUENCY_RESULT_BYTES = 64 * 1024 * 1024
MAX_TEXT_FREQUENCY_WORK = 20_000_000


def _fail(
    where: str,
    message: str,
    *,
    code: str = ErrorCode.INVALID_INPUT,
    category: str = ErrorCategory.VALIDATION,
    payload: dict[str, Any] | None = None,
) -> None:
    extra = {"where": where}
    if payload:
        extra.update(payload)
    raise NovaError(f"{where}: {message}", code=code, category=category, payload=extra)


def _utf8_length(text: str, where: str, *, limit: int | None = None, kind: str = "text_bytes", initial_bytes: int = 0) -> int:
    """Count UTF-8 bytes without allocating an encoded copy; reject lone surrogates."""
    if limit is None:
        limit = MAX_TEXT_BYTES
    total = initial_bytes
    for character in text:
        cp = ord(character)
        if 0xD800 <= cp <= 0xDFFF:
            _fail(where, "text must contain valid Unicode scalar values.")
        if cp <= 0x7F:
            total += 1
        elif cp <= 0x7FF:
            total += 2
        elif cp <= 0xFFFF:
            total += 3
        else:
            total += 4
        if total > limit:
            _fail(
                where,
                f"text exceeds the {limit}-byte limit.",
                code=ErrorCode.LIMIT_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"limit": limit, "kind": kind},
            )
    return total


def _is_whitespace_1(character: str) -> bool:
    """Pinned whitespace table used by the v1 tokenizer.

    The table includes Unicode White_Space plus U+001C..U+001F for compatibility
    with common ASCII text separators. It does not consult host Unicode or locale data.
    """
    cp = ord(character)
    return (
        0x0009 <= cp <= 0x000D
        or 0x001C <= cp <= 0x0020
        or cp in {
            0x0085, 0x00A0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000,
        }
        or 0x2000 <= cp <= 0x200A
    )


def tokenize_whitespace_1(text: str, *, max_tokens: int, where: str) -> tuple[str, ...]:
    """Split only on the pinned whitespace table; punctuation remains in tokens."""
    if type(text) is not str:
        _fail(where, "text must be a plain Unicode string.")
    if type(max_tokens) is not int or max_tokens < 0:
        _fail(where, "max_tokens must be a non-negative integer.")
    _utf8_length(text, where)

    tokens: list[str] = []
    start: int | None = None
    for index, character in enumerate(text):
        if _is_whitespace_1(character):
            if start is not None:
                tokens.append(text[start:index])
                start = None
                if len(tokens) > max_tokens:
                    _fail(
                        where,
                        f"token count exceeds the limit of {max_tokens}.",
                        code=ErrorCode.LIMIT_EXCEEDED,
                        category=ErrorCategory.RESOURCE,
                        payload={"limit": max_tokens, "kind": "token_count"},
                    )
        elif start is None:
            start = index
    if start is not None:
        tokens.append(text[start:])
    if len(tokens) > max_tokens:
        _fail(
            where,
            f"token count exceeds the limit of {max_tokens}.",
            code=ErrorCode.LIMIT_EXCEEDED,
            category=ErrorCategory.RESOURCE,
            payload={"limit": max_tokens, "kind": "token_count"},
        )
    return tuple(tokens)


def _normalize(
    text: str,
    normalization: str,
    where: str,
    normalize_arabic: Callable[[str, str], str],
) -> str:
    if normalization == NORMALIZATION_NONE:
        return text
    if normalization == NORMALIZATION_ARABIC_1:
        return normalize_arabic(text, NORMALIZATION_ARABIC_1)
    _fail(
        where,
        f"unsupported normalization {normalization!r}; expected 'none' or 'arabic_1'.",
        code=ErrorCode.UNSUPPORTED_OPERATION,
        category=ErrorCategory.UNSUPPORTED,
        payload={"normalization": normalization},
    )


def _serialize_frequency(
    kind: str,
    n: int,
    normalization: str,
    tokenizer: str,
    counts: Counter,
    where: str,
) -> str:
    """Serialize sorted counts incrementally without a full intermediate entries list."""
    encoder = json.JSONEncoder(
        ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    )
    stream = StringIO()
    total_bytes = 0

    def write(chunk: str) -> None:
        nonlocal total_bytes
        total_bytes = _utf8_length(
            chunk, where, limit=MAX_FREQUENCY_RESULT_BYTES,
            kind="result_bytes", initial_bytes=total_bytes,
        )
        stream.write(chunk)

    # Top-level keys are sorted lexicographically: entries is first.
    # Emit one entry at a time; do not allocate a second list of result dictionaries.
    write('{"entries":[')
    for index, key in enumerate(sorted(counts)):
        if index:
            write(",")
        if kind == "token":
            entry = {"token": key, "count": counts[key]}
        else:
            # A tuple is already a JSON array; do not allocate a second list.
            entry = {"tokens": key, "count": counts[key]}
        for chunk in encoder.iterencode(entry):
            write(chunk)

    tail = {
        "format": RESULT_FORMAT,
        "kind": kind,
        "n": n,
        "normalization": normalization,
        "tokenizer": tokenizer,
    }
    # Close the entries array, then append the remaining top-level keys in
    # canonical order (the encoder sorts the tail object's keys).
    write("],")
    write(encoder.encode(tail)[1:])
    return stream.getvalue()


def _prepare_tokens(
    text: Any,
    tokenizer: Any,
    normalization: Any,
    where: str,
    *,
    max_array_length: int,
    normalize_arabic: Callable[[str, str], str],
) -> tuple[str, ...]:
    if type(tokenizer) is not str or tokenizer != TOKENIZER_VERSION:
        _fail(
            where,
            f"unsupported tokenizer {tokenizer!r}; expected {TOKENIZER_VERSION!r}.",
            code=ErrorCode.UNSUPPORTED_OPERATION,
            category=ErrorCategory.UNSUPPORTED,
            payload={"tokenizer": tokenizer},
        )
    if type(normalization) is not str:
        _fail(where, "normalization must be a plain string.")
    if type(text) is not str:
        _fail(where, "text must be a plain Unicode string.")
    # Bound the caller-provided payload before normalization can allocate a
    # transformed copy; tokenize_whitespace_1 checks the normalized result too.
    _utf8_length(text, where)
    normalized = _normalize(text, normalization, where, normalize_arabic)
    return tokenize_whitespace_1(normalized, max_tokens=max_array_length, where=where)


def evaluate(
    op: str,
    args: Sequence[Any],
    where: str,
    *,
    max_array_length: int,
    normalize_arabic: Callable[[str, str], str],
) -> str:
    """Evaluate a registered text-frequency operation as versioned canonical JSON."""
    if op == TOKEN_FREQUENCY_OP:
        if len(args) != 3:
            _fail(where, f"{op} expects exactly 3 arguments.")
        text, tokenizer, normalization = args
        tokens = _prepare_tokens(
            text, tokenizer, normalization, where,
            max_array_length=max_array_length, normalize_arabic=normalize_arabic,
        )
        counts = Counter(tokens)
        del tokens
        return _serialize_frequency("token", 1, normalization, tokenizer, counts, where)

    if op == NGRAM_FREQUENCY_OP:
        if len(args) != 4:
            _fail(where, f"{op} expects exactly 4 arguments.")
        text, n, tokenizer, normalization = args
        if type(n) is not int or n < 1 or n > 2**31 - 1:
            _fail(where, "n must be a positive i32.")
        tokens = _prepare_tokens(
            text, tokenizer, normalization, where,
            max_array_length=max_array_length, normalize_arabic=normalize_arabic,
        )
        windows = max(0, len(tokens) - n + 1)
        work = windows * n
        if work > MAX_TEXT_FREQUENCY_WORK:
            _fail(
                where,
                f"n-gram work {work} exceeds the limit of {MAX_TEXT_FREQUENCY_WORK}.",
                code=ErrorCode.LIMIT_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"limit": MAX_TEXT_FREQUENCY_WORK, "kind": "ngram_work", "work": work},
            )
        counts: Counter[tuple[str, ...]] = Counter(
            tuple(tokens[index:index + n]) for index in range(windows)
        )
        del tokens
        return _serialize_frequency("ngram", n, normalization, tokenizer, counts, where)

    _fail(
        where,
        f"unsupported text-frequency operation {op!r}.",
        code=ErrorCode.UNSUPPORTED_OPERATION,
        category=ErrorCategory.UNSUPPORTED,
        payload={"op": op},
    )
