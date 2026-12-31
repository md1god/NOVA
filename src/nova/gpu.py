"""GPU compute abstraction descriptors (U10-2, no runtime execution)."""
from __future__ import annotations

from dataclasses import dataclass


SUPPORTED_BACKENDS = ('webgpu', 'vulkan', 'metal', 'direct3d12', 'cpu-sim')


@dataclass(frozen=True)
class ComputeKernel:
    name: str
    backend: str
    workgroup_size: tuple[int, int, int]
    buffers: tuple[str, ...]

    def validate(self) -> None:
        if not self.name:
            raise ValueError('kernel name required')
        if self.backend not in SUPPORTED_BACKENDS:
            raise ValueError(f'unsupported backend: {self.backend}')
        if len(self.workgroup_size) != 3 or any((not isinstance(x, int) or x <= 0) for x in self.workgroup_size):
            raise ValueError('workgroup_size must be 3 positive ints')
        if not self.buffers:
            raise ValueError('buffers required')
        seen = set()
        for b in self.buffers:
            if not b or b in seen:
                raise ValueError('invalid/duplicate buffer')
            seen.add(b)
