"""Shared error type and stable error taxonomy.

C6 (accepted-experimental, not frozen): machine-readable codes/categories are the
stable contract; human messages are non-normative. Payload is a JSON-safe dict.
"""
from __future__ import annotations

from typing import Any


class ErrorCategory:
    """Stable error categories (C6)."""

    VALIDATION = "validation"
    EXECUTION = "execution"
    CAPABILITY = "capability"
    RESOURCE = "resource"
    CANCELLATION = "cancellation"
    UNSUPPORTED = "unsupported"


class ErrorCode:
    """Stable machine-readable error codes (C6)."""

    # Validation / parse / structure.
    VALIDATION_ERROR = "nova.validation.error"
    INVALID_INPUT = "nova.validation.invalid_input"
    UNKNOWN_GRAPH = "nova.validation.unknown_graph"
    UNKNOWN_OPERATION = "nova.validation.unknown_operation"
    LIMIT_EXCEEDED = "nova.validation.limit_exceeded"

    # Execution.
    EXECUTION_ERROR = "nova.execution.error"
    DIVIDE_BY_ZERO = "nova.execution.divide_by_zero"
    OVERFLOW = "nova.execution.overflow"
    PRECONDITION_FAILED = "nova.execution.precondition_failed"
    POSTCONDITION_FAILED = "nova.execution.postcondition_failed"
    ASSERTION_FAILED = "nova.execution.assertion_failed"

    # Capability / authority.
    CAPABILITY_MISSING = "nova.capability.missing"
    CAPABILITY_REVOKED = "nova.capability.revoked"
    CAPABILITY_AUTHORITY = "nova.capability.authority_mismatch"

    # Resource / budget / limits (C9 safe points).
    STEP_BUDGET_EXCEEDED = "nova.resource.step_budget_exceeded"
    WORK_BUDGET_EXCEEDED = "nova.resource.work_budget_exceeded"
    CELL_BUDGET_EXCEEDED = "nova.resource.cell_budget_exceeded"
    ITERATION_LIMIT_EXCEEDED = "nova.resource.iteration_limit_exceeded"

    # Cancellation (C9 safe point).
    CANCELLED = "nova.cancellation.cancelled"

    # Unsupported backend/operation.
    UNSUPPORTED = "nova.unsupported.error"
    UNSUPPORTED_OPERATION = "nova.unsupported.operation"
    UNSUPPORTED_BACKEND = "nova.unsupported.backend"


class NovaError(Exception):
    """A parse, validation, or execution error in a NOVA module.

    ``code`` and ``category`` are the stable machine-readable contract (C6,
    accepted-experimental). ``message`` is human-readable and non-normative.
    ``payload`` carries structured, JSON-safe details with a fixed per-code shape.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str = ErrorCode.VALIDATION_ERROR,
        category: str = ErrorCategory.VALIDATION,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = str(message)
        self.code = str(code)
        self.category = str(category)
        self.payload = dict(payload) if payload else {}

    def __str__(self) -> str:
        return self.message

    def to_dict(self) -> dict[str, Any]:
        """Return a stable machine-readable representation."""
        return {
            "code": self.code,
            "category": self.category,
            "message": self.message,
            "payload": dict(self.payload),
        }

    def __repr__(self) -> str:
        return f"NovaError(code={self.code!r}, category={self.category!r}, message={self.message!r})"
