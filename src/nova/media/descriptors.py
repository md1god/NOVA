from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WindowConfig:
    title: str
    width: int
    height: int

    def validate(self) -> None:
        if not self.title:
            raise ValueError('title required')
        if not isinstance(self.width, int) or not isinstance(self.height, int) or self.width <= 0 or self.height <= 0:
            raise ValueError('width/height must be positive ints')


@dataclass(frozen=True)
class AudioBuffer:
    sample_rate: int
    channels: int
    frames: int

    def validate(self) -> None:
        for name, v in [('sample_rate', self.sample_rate), ('channels', self.channels), ('frames', self.frames)]:
            if not isinstance(v, int) or v <= 0:
                raise ValueError(f'{name} must be positive int')
        if self.channels > 8:
            raise ValueError('channels too large')


@dataclass(frozen=True)
class AssetRef:
    kind: str
    uri: str

    def validate(self) -> None:
        if self.kind not in ('image', 'audio', 'font', 'mesh', 'data'):
            raise ValueError('unsupported asset kind')
        if not self.uri or '://' in self.uri or self.uri.startswith('/'):
            # only relative logical names/paths in this slice
            raise ValueError('uri must be a relative logical asset ref')
