"""Freestanding target descriptor (U16-1 scaffold)."""
from __future__ import annotations

TARGET = {
    'name': 'nova-freestanding-x86_64',
    'os': None,
    'libc': False,
    'entry': 'nova_entry',
    'status': 'scaffold',
}


def get_target() -> dict:
    return dict(TARGET)
