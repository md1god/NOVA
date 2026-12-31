from __future__ import annotations
import unicodedata

def normalize_nfkc(s: str) -> str:
    if not isinstance(s, str): raise TypeError('str required')
    return unicodedata.normalize('NFKC', s)

def is_ascii_text(s: str) -> bool:
    if not isinstance(s, str): raise TypeError('str required')
    return s.isascii()

def codepoints(s: str) -> list[int]:
    if not isinstance(s, str): raise TypeError('str required')
    return [ord(ch) for ch in s]
