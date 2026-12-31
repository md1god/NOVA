"""Compatibility shim for U12-2 proof checker (see proof_checker.py)."""
from .proof_checker import (  # noqa: F401
    check_proof,
    check_proof_artifact,
)

__all__ = ["check_proof", "check_proof_artifact", "summarize_result"]


def summarize_result(result: dict) -> dict:
    return {
        "status": result.get("status"),
        "assumption_count": result.get("assumption_count"),
        "proof_nodes": result.get("proof_nodes"),
    }
