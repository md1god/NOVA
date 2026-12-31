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


# Short fix hints per stable C6 code. Non-normative; safe to show to users/tools.
ERROR_HINTS: dict[str, str] = {
    ErrorCode.VALIDATION_ERROR: "Check module/field structure and types against the NOVA schema.",
    ErrorCode.INVALID_INPUT: "Check the input name/value and use the expected type/format.",
    ErrorCode.UNKNOWN_GRAPH: "Use an existing graph name (or omit --graph to use the default).",
    ErrorCode.UNKNOWN_OPERATION: "Use a supported op id/version or switch to a backend that supports it.",
    ErrorCode.LIMIT_EXCEEDED: "Reduce input size or raise the relevant limit if appropriate.",
    ErrorCode.EXECUTION_ERROR: "Inspect the failing node/input values and operation preconditions.",
    ErrorCode.DIVIDE_BY_ZERO: "Ensure divisor/denominator is non-zero before division/mod.",
    ErrorCode.OVERFLOW: "Use a wider type or values that stay within the representable range.",
    ErrorCode.PRECONDITION_FAILED: "Satisfy the operation precondition reported in the error details.",
    ErrorCode.POSTCONDITION_FAILED: "Check the operation inputs; this indicates a violated postcondition.",
    ErrorCode.ASSERTION_FAILED: "Check the asserted condition and the values that fed it.",
    ErrorCode.CAPABILITY_MISSING: "Grant the required capability or remove the operation that needs it.",
    ErrorCode.CAPABILITY_REVOKED: "Use an active (non-revoked) capability grant.",
    ErrorCode.CAPABILITY_AUTHORITY: "Grant a capability with the matching authority kind.",
    ErrorCode.STEP_BUDGET_EXCEEDED: "Reduce work or increase --max-steps for the interpreter run.",
    ErrorCode.WORK_BUDGET_EXCEEDED: "Reduce work or increase --max-work for the interpreter run.",
    ErrorCode.CELL_BUDGET_EXCEEDED: "Reduce array sizes or increase --max-cells for the interpreter run.",
    ErrorCode.ITERATION_LIMIT_EXCEEDED: "Reduce iterations or increase the configured iteration limit.",
    ErrorCode.CANCELLED: "The run was cancelled at a safe point; retry if needed.",
    ErrorCode.UNSUPPORTED: "Use a supported feature/backend or remove the unsupported construct.",
    ErrorCode.UNSUPPORTED_OPERATION: "Use a supported op or choose a backend that implements it.",
    ErrorCode.UNSUPPORTED_BACKEND: "Choose a backend that supports this module/operation.",
}


def hint_for_code(code: str) -> str:
    """Return a short non-normative fix hint for a C6 error code."""
    return ERROR_HINTS.get(str(code), "Inspect the error code, message, and payload for details.")

def diagnostic_for(error: NovaError) -> dict[str, str]:
    """Return a stable, user-facing diagnostic summary for a NovaError."""
    return {
        "code": error.code,
        "category": error.category,
        "message": str(error),
        "hint": hint_for_code(error.code),
    }
