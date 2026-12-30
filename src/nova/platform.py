"""Explicit native-platform descriptors for the NOVA UI abstraction research slice.

This module describes a target and the UI backend selected by the application.
It does not detect the host, create windows, invoke native APIs, or grant access
to clipboard/files/notifications.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .errors import ErrorCategory, ErrorCode, NovaError

PLATFORM_DESCRIPTOR_FORMAT = "nova.platform-descriptor/0.1"
MAX_PLATFORM_VERSION_LENGTH = 64
MAX_CAPABILITIES = 64

BACKENDS_BY_PLATFORM = {
    "windows": frozenset({"winui3", "win32"}),
    "macos": frozenset({"swiftui", "appkit"}),
    "linux": frozenset({"gtk4-libadwaita"}),
    "ios": frozenset({"swiftui", "uikit"}),
    "android": frozenset({"jetpack-compose", "android-views"}),
    "web": frozenset({"dom"}),
}
PLATFORM_CAPABILITIES = frozenset({
    "accessibility.dynamic_text",
    "accessibility.high_contrast",
    "accessibility.screen_reader",
    "clipboard.read",
    "clipboard.write",
    "dialog.file_open",
    "dialog.file_save",
    "display.adaptive_layout",
    "display.hidpi",
    "input.keyboard",
    "input.pen",
    "input.pointer",
    "input.touch",
    "notifications.local",
    "window.multiple",
    "window.resize",
})
_ARCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+ -]{0,63}$")
_FIELDS = {
    "format", "platform", "backend", "platform_version", "architecture",
    "capabilities", "digest",
}


def _fail(message: str, *, unsupported: bool = False) -> None:
    raise NovaError(
        f"platform descriptor: {message}",
        code=ErrorCode.UNSUPPORTED_OPERATION if unsupported else ErrorCode.INVALID_INPUT,
        category=ErrorCategory.UNSUPPORTED if unsupported else ErrorCategory.VALIDATION,
        payload={"where": "platform descriptor"},
    )


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8", errors="strict")


def _digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def build_platform_descriptor(
    *,
    platform: str,
    backend: str,
    platform_version: str,
    architecture: str,
    capabilities: tuple[str, ...] | list[str],
) -> dict[str, Any]:
    """Build a deterministic descriptor from explicit application/host declarations."""
    if type(platform) is not str or platform not in BACKENDS_BY_PLATFORM:
        _fail(f"unsupported platform {platform!r}.", unsupported=True)
    if type(backend) is not str or backend not in BACKENDS_BY_PLATFORM[platform]:
        _fail(f"backend {backend!r} is not declared for platform {platform!r}.", unsupported=True)
    if type(platform_version) is not str or not _VERSION.fullmatch(platform_version):
        _fail("platform_version must be a bounded non-empty version label.")
    if type(architecture) is not str or not _ARCH.fullmatch(architecture):
        _fail("architecture must be a bounded identifier.")
    if type(capabilities) not in (tuple, list) or len(capabilities) > MAX_CAPABILITIES:
        _fail(f"capabilities must be a bounded array of at most {MAX_CAPABILITIES} entries.")
    if not all(type(item) is str and item in PLATFORM_CAPABILITIES for item in capabilities):
        _fail("capabilities contains an unknown identifier.")
    if len(set(capabilities)) != len(capabilities):
        _fail("capabilities must be unique.")
    payload = {
        "format": PLATFORM_DESCRIPTOR_FORMAT,
        "platform": platform,
        "backend": backend,
        "platform_version": platform_version,
        "architecture": architecture,
        "capabilities": sorted(capabilities),
    }
    return {**payload, "digest": _digest(payload)}


def validate_platform_descriptor(value: Any) -> dict[str, Any]:
    """Validate a descriptor received from an untrusted document."""
    if type(value) is not dict or set(value) != _FIELDS:
        _fail("descriptor must contain exactly the declared fields.")
    if value["format"] != PLATFORM_DESCRIPTOR_FORMAT:
        _fail("unsupported descriptor format.", unsupported=True)
    platform = value["platform"]
    backend = value["backend"]
    if type(platform) is not str or platform not in BACKENDS_BY_PLATFORM:
        _fail("platform is unknown.", unsupported=True)
    if type(backend) is not str or backend not in BACKENDS_BY_PLATFORM[platform]:
        _fail("backend is not supported by the declared platform.", unsupported=True)
    if type(value["platform_version"]) is not str or not _VERSION.fullmatch(value["platform_version"]):
        _fail("platform_version is malformed.")
    if type(value["architecture"]) is not str or not _ARCH.fullmatch(value["architecture"]):
        _fail("architecture is malformed.")
    capabilities = value["capabilities"]
    if type(capabilities) is not list or len(capabilities) > MAX_CAPABILITIES:
        _fail("capabilities must be a bounded array.")
    if not all(type(item) is str and item in PLATFORM_CAPABILITIES for item in capabilities):
        _fail("capabilities contains an unknown identifier.")
    if capabilities != sorted(set(capabilities)):
        _fail("capabilities must be unique and sorted.")
    if type(value["digest"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", value["digest"]):
        _fail("digest must be a lowercase SHA-256 value.")
    payload = {key: value[key] for key in _FIELDS if key != "digest"}
    if _digest(payload) != value["digest"]:
        _fail("descriptor digest does not match its contents.")
    return value


def declares_capability(descriptor: Any, capability: str) -> bool:
    """Return whether a validated descriptor declares a capability; this grants nothing."""
    value = validate_platform_descriptor(descriptor)
    if type(capability) is not str or capability not in PLATFORM_CAPABILITIES:
        _fail(f"unknown capability {capability!r}.", unsupported=True)
    return capability in value["capabilities"]
