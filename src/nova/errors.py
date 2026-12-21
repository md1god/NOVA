"""Shared error type (kept separate so ``core`` and ``numeric`` can both import it)."""


class NovaError(Exception):
    """A parse, validation, or execution error in a NOVA module."""
