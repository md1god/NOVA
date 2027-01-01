"""WASM capability profiles (U7-2).

Defines deterministic browser/WASI execution profiles for NOVA WASM artifacts.
No runtime network access; profiles are declarative contracts used by tooling.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WasmProfile:
    name: str
    runtime: str  # browser|wasi
    capabilities: tuple[str, ...]
    memory_max_pages: int
    deterministic: bool = True

    def validate(self) -> None:
        if self.runtime not in {"browser", "wasi"}:
            raise ValueError("runtime must be browser|wasi")
        if self.memory_max_pages <= 0:
            raise ValueError("memory_max_pages must be > 0")
        for c in self.capabilities:
            if not c or ":" not in c:
                raise ValueError("capability must be namespaced")
        if not self.deterministic:
            raise ValueError("NOVA WASM profiles must be deterministic")


BROWSER_PROFILE = WasmProfile(
    name="browser-core-v1",
    runtime="browser",
    capabilities=("trace:write", "memory:linear"),
    memory_max_pages=1024,  # 64MiB
)

WASI_PROFILE = WasmProfile(
    name="wasi-core-v1",
    runtime="wasi",
    capabilities=("trace:write", "memory:linear", "fs:read", "clock:read"),
    memory_max_pages=1024,
)

PROFILES = {p.name: p for p in (BROWSER_PROFILE, WASI_PROFILE)}


def get_profile(name: str) -> WasmProfile:
    try:
        return PROFILES[name]
    except KeyError as e:
        raise KeyError(f"unknown profile: {name}") from e


def profile_for_runtime(runtime: str) -> WasmProfile:
    if runtime == "browser":
        return BROWSER_PROFILE
    if runtime == "wasi":
        return WASI_PROFILE
    raise ValueError("runtime must be browser|wasi")
