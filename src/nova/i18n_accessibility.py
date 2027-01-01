"""Accessibility/localization helpers (U8-5)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LocaleBundle:
    locale: str
    messages: dict[str, str]

    def get(self, key: str) -> str:
        return self.messages[key]


def check_accessibility_label(label: str | None) -> list[str]:
    errs = []
    if not label or not label.strip():
        errs.append("missing label")
    return errs


def check_contrast_ratio(fg_lum: float, bg_lum: float, minimum: float = 4.5) -> bool:
    lighter = max(fg_lum, bg_lum)
    darker = min(fg_lum, bg_lum)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return ratio >= minimum
