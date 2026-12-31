from __future__ import annotations


def is_ascii(s: str) -> bool:
    if not isinstance(s, str):
        raise TypeError('str required')
    return all(ord(ch) < 128 for ch in s)


def trim_ascii(s: str) -> str:
    if not isinstance(s, str):
        raise TypeError('str required')
    # deterministic ASCII whitespace trim only
    i = 0
    j = len(s)
    ws = {' ', '\t', '\n', '\r', '\f', '\v'}
    while i < j and s[i] in ws:
        i += 1
    while j > i and s[j-1] in ws:
        j -= 1
    return s[i:j]
