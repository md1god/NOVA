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

def validate_target(desc: dict) -> None:
    required = ('name','os','libc','entry','status')
    for k in required:
        if k not in desc:
            raise ValueError(f'missing {k}')
    if not isinstance(desc['name'], str) or not desc['name']:
        raise ValueError('name required')
    if not isinstance(desc['entry'], str) or not desc['entry']:
        raise ValueError('entry required')
    if desc['status'] not in ('scaffold','validated'):
        raise ValueError('invalid status')

