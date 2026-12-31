from __future__ import annotations

def select_execution_mode(*, accel_available: bool, accel_measured: bool, deterministic_required: bool) -> dict:
    """Small decision slice for U17-6: never claim hw accel path without measurement."""
    deterministic_required = bool(deterministic_required)
    if accel_available and accel_measured and not deterministic_required:
        mode = 'accelerated-verified'
        reason = 'accelerator available and measured'
        safe = True
    elif accel_available and accel_measured and deterministic_required:
        mode = 'software-fallback'
        reason = 'deterministic execution required; using portable software fallback'
        safe = True
    elif accel_available and not accel_measured:
        mode = 'software-fallback'
        reason = 'accelerator present but not measured/verified; fallback for safety'
        safe = True
    else:
        mode = 'software-fallback'
        reason = 'no accelerator available'
        safe = True
    return {
        'mode': mode,
        'deterministic_required': deterministic_required,
        'safe': safe,
        'reason': reason,
    }
