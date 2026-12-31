from __future__ import annotations

def select_execution_mode(*, accel_available: bool, accel_measured: bool, deterministic_required: bool) -> dict:
    '''Small decision slice for U17-6: never claim hw accel path without measurement.'''
    if accel_available and accel_measured:
        mode = 'accelerated-verified'
        reason = 'accelerator available and measured'
    elif accel_available and not accel_measured:
        mode = 'software-fallback'
        reason = 'accelerator present but not measured/verified; fallback for safety'
    else:
        mode = 'software-fallback'
        reason = 'no accelerator available'
    return {
        'mode': mode,
        'deterministic_required': bool(deterministic_required),
        'safe': mode == 'software-fallback' or (mode == 'accelerated-verified' and not deterministic_required) or mode == 'accelerated-verified',
        'reason': reason,
    }
