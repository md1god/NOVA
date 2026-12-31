from __future__ import annotations


def parse_duration_ms(text: str) -> int:
    """Parse simple duration like '1500ms', '2s', '3m', '1h' into milliseconds."""
    if not isinstance(text, str) or not text:
        raise ValueError('duration required')
    units = [('ms', 1), ('s', 1000), ('m', 60_000), ('h', 3_600_000)]
    for suf, mul in units:
        if text.endswith(suf):
            num = text[:-len(suf)]
            if not num or not num.isdigit():
                raise ValueError('invalid duration')
            return int(num) * mul
    raise ValueError('unsupported duration unit')


def format_duration_ms(ms: int) -> str:
    if not isinstance(ms, int) or isinstance(ms, bool) or ms < 0:
        raise ValueError('ms must be non-negative int')
    if ms % 3_600_000 == 0 and ms != 0:
        return f'{ms // 3_600_000}h'
    if ms % 60_000 == 0 and ms != 0:
        return f'{ms // 60_000}m'
    if ms % 1000 == 0 and ms != 0:
        return f'{ms // 1000}s'
    return f'{ms}ms'
