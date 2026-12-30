# U9-1 — Native UI and platform abstraction research

**Status: partial research + descriptor prototype.** This note records a provider-neutral platform contract and a tested descriptor. It does not ship a native window, widget toolkit, accessibility bridge, or device API implementation.

## 1. Research findings

| Target | Native UI family to prototype | Platform-specific review source |
|---|---|---|
| Windows | WinUI 3 / Windows App SDK; retain a narrow Win32 interop boundary where needed | Microsoft describes WinUI 3 as its recommended native UI framework for new Windows apps: https://learn.microsoft.com/windows/apps/winui/winui3/ |
| macOS | SwiftUI first, with AppKit interop for platform gaps | Apple HIG treats macOS as a platform-specific design target and separates shared design foundations from platform patterns: https://developer.apple.com/design/human-interface-guidelines/ |
| iOS | SwiftUI first, UIKit interop for platform-specific controls and lifecycle | Apple documents scenes, platform windows, accessibility and focus-based navigation as core interface concerns: https://developer.apple.com/documentation/technologyoverviews/interface-fundamentals |
| Linux desktop | GTK 4 + libadwaita as the first reference adapter | GNOME HIG is explicitly written for recent GNOME/GTK 4/libadwaita and includes platform interaction patterns: https://developer.gnome.org/hig/index.html |
| Android | Jetpack Compose as the first declarative adapter, with Android Views interop | Research target only in this slice; no Android runtime or design-system conformance is claimed. |
| Web | DOM adapter, not a native UI backend | Web remains its own host adapter; it must not pretend browser APIs are native desktop APIs. |

Shared abstractions should cover window lifecycle, semantic controls, layout constraints, keyboard/pointer/touch input, accessibility tree, theme/scale, clipboard and dialogs as *declared host services*. They must not erase platform-specific behavior or silently claim support that an adapter has not tested.

## 2. Architecture decision

1. Keep NOVA Core independent of windowing toolkits. UI backends are host adapters outside the pure Core operation registry.
2. Select platform and backend explicitly in the application/host configuration. Do not guess from sys.platform and silently change behavior.
3. Represent support as a sorted set of stable capability identifiers on a versioned descriptor. A descriptor reports support; it does not grant access or prove that the feature works on every device.
4. Model file pickers, clipboard, notifications, microphone, camera, input capture and window management as explicit host services/capabilities. Permission to call them comes from host grants, never from a platform manifest.
5. Preserve accessibility semantics in a platform-neutral tree (role, accessible name, value, state, actions, focus order); native adapters map that tree into their accessibility APIs.
6. Keep native extensions possible. A common contract must not reduce every target to the least-capable UI; optional adapter extensions must be explicitly declared and fail closed when missing.

## 3. Descriptor prototype

The partial implementation is src/nova/platform.py. It defines the v0.1 platform descriptor with:

- platform, selected backend, platform version label and architecture;
- a bounded, sorted set of supported capability identifiers;
- a SHA-256 digest over canonical JSON;
- strict platform/backend pairings, closed fields and fail-closed validation.

The prototype currently recognizes Windows (WinUI 3/Win32), macOS (SwiftUI/AppKit), Linux (GTK 4/libadwaita), iOS (SwiftUI/UIKit), Android (Jetpack Compose/Views), and Web (DOM). These are candidate adapters, not implemented renderers.

## 4. Accessibility and adaptive UI acceptance gates

Every adapter must be tested with keyboard-only navigation, screen readers/accessible names, high contrast, text scaling, focus visibility, reduced motion where available, right-to-left layout, touch/pointer/pen where supported, resize/orientation changes, and multi-window behavior where supported. GNOME's accessibility guidance specifically calls out accessible names, screen-reader behavior, high contrast, large text and keyboard navigation: https://developer.gnome.org/hig/guidelines/accessibility.html. Apple's layout guidance calls for adaptive layouts across sizes/orientations and text/locale conditions: https://developer.apple.com/design/human-interface-guidelines/layout. Microsoft's current Windows guidance groups layout, interaction, window behavior, shell integration and accessibility under a platform-native design system: https://learn.microsoft.com/en-us/windows/apps/design/devices/designing-for-mr.

## 5. Not implemented

- No actual WinUI, AppKit/SwiftUI, GTK, UIKit, Compose or DOM rendering adapter.
- No window manager, event loop, widget tree, native accessibility bridge or platform package.
- No real device capability probe, permissions dialog, file picker, clipboard or notification adapter.
- No cross-platform UI snapshots, accessibility automation, or Windows/macOS/iOS/Android runner evidence.

U9-1 remains partial until at least two real adapters implement the same representative window/control/accessibility workload and automated platform-specific conformance passes.
