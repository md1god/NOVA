"""Shader interop descriptors (U10-2, no GPU execution)."""
from __future__ import annotations

from dataclasses import dataclass


SUPPORTED_STAGES = ('vertex', 'fragment', 'compute')
SUPPORTED_FORMATS = ('wgsl', 'spirv', 'msl', 'hlsl', 'glsl')


@dataclass(frozen=True)
class ShaderModule:
    name: str
    stage: str
    fmt: str
    entrypoint: str
    source: str

    def validate(self) -> None:
        if not self.name or not self.entrypoint:
            raise ValueError('name and entrypoint required')
        if self.stage not in SUPPORTED_STAGES:
            raise ValueError(f'unsupported stage: {self.stage}')
        if self.fmt not in SUPPORTED_FORMATS:
            raise ValueError(f'unsupported format: {self.fmt}')
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError('source required')
