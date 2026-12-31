# NOVA desktop app templates (U9-2 scaffold)

Templates are platform-agnostic scaffolds that bind NOVA modules to a host UI shell.
No native toolkit is bundled.

## Targets
- windows
- linux
- macos

## Contract
- UI events enter as explicit host inputs.
- NOVA module execution remains deterministic given inputs.
- Rendering/OS integration is host-provided capability.
