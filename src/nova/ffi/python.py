"""Python binding/runtime bridge (U6-3).

Provides a real Python-callable bridge into NOVA graph execution and
stdlib/scientific-data interoperability (lists, array.array, optional numpy).
No network, no pip install.
"""
from __future__ import annotations

from array import array
from dataclasses import dataclass
from typing import Any, Callable

from nova.core import execute_module, validate_module


@dataclass(frozen=True)
class PythonBinding:
    module: str
    function: str
    signature: str
    ownership: str  # borrowed|copied
    error_mode: str  # exception

    def validate(self) -> None:
        if not self.module or not self.function or not self.signature:
            raise ValueError("module/function/signature required")
        if self.ownership not in ("borrowed", "copied"):
            raise ValueError("invalid ownership")
        if self.error_mode != "exception":
            raise ValueError("invalid error_mode")


class NovaPythonBridge:
    """Real Python binding over NOVA module execution."""

    def __init__(self, module: dict[str, Any]):
        validate_module(module)
        self.module = module

    def call(self, graph: str, inputs: dict[str, Any] | None = None) -> dict[str, Any]:
        return execute_module(self.module, graph, {}, inputs or {})

    def make_callable(self, graph: str, arg_names: list[str]) -> Callable[..., dict[str, Any]]:
        def fn(*args: Any) -> dict[str, Any]:
            if len(args) != len(arg_names):
                raise TypeError(f"expected {len(arg_names)} args, got {len(args)}")
            return self.call(graph, dict(zip(arg_names, args)))
        return fn


# ---- scientific-library interoperability helpers (stdlib, optional numpy) ----

def to_f64_list(value: Any) -> list[float]:
    """Accept list/tuple/array('d')/numpy-like sequence -> list[float]."""
    if isinstance(value, array):
        if value.typecode != "d":
            value = array("d", value)
        return value.tolist()
    # numpy optional interop (no import required if absent)
    if hasattr(value, "tolist") and hasattr(value, "dtype"):
        return [float(x) for x in value.tolist()]
    return [float(x) for x in value]


def from_f64_list(values: list[float], *, as_array: bool = False) -> list[float] | array:
    if as_array:
        return array("d", [float(x) for x in values])
    return [float(x) for x in values]


def try_numpy_array(values: list[float]):
    """Return numpy.ndarray if numpy is installed, else array('d'). No pip install."""
    try:
        import numpy as np  # type: ignore
    except Exception:
        return array("d", [float(x) for x in values])
    return np.array([float(x) for x in values], dtype=float)
