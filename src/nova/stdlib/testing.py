from __future__ import annotations

def assert_eq(actual, expected, msg: str = '') -> None:
    if actual != expected:
        raise AssertionError(msg or f'{actual!r} != {expected!r}')

def assert_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except Exception as e:
        if isinstance(e, exc_type):
            return e
        raise
    raise AssertionError(f'expected {exc_type.__name__}')
