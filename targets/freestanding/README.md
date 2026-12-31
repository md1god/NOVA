# U16-1 Freestanding target scaffold

## Status
Scaffold only (no bootable kernel/runtime).

## Target contract (initial)
- 	arget: 
ova-freestanding-x86_64
- no OS assumptions (no libc, no filesystem, no network)
- entry: 
ova_entry() called by platform boot shim
- panic/abort: halt loop
- memory: provided by bootloader/platform as explicit regions

## Files
- link.ld - placeholder linker script (not validated on hardware)
- entry.c - minimal freestanding entry stub

## Limits
- Not built in CI, not boot-tested, no cross-compiler toolchain pinned.
- Requires boot/hardware/toolchain decisions for completion.
