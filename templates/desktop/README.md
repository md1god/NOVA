# NOVA desktop app templates (U9-2)

Platform-specific desktop templates that bind NOVA modules to a host UI shell.
No native toolkit is bundled.

## Targets
- Windows: 	emplates/desktop/windows/manifest.json
- Linux: 	emplates/desktop/linux/manifest.json
- macOS: 	emplates/desktop/macos/manifest.json

## Contract
- UI events enter as explicit host inputs.
- NOVA module execution remains deterministic given inputs.
- Rendering/OS integration is host-provided capability.
