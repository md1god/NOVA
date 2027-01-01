# Audit backlog (medium/low) — record only, not fixed

This file records reported audit items not fixed in the hardening PR series. Each item needs reproduction before any fix.

## Open (not fixed)
- core.load_module: string argument can be read as a file path when it exists (CLI depends on this) — decide safe contract; size checked only after encoding for inline string (early len guard possible). (tracked for Step 1 hardening follow-up)
- text.py: handle/fails body reading caller nodes (scope leak); id collisions (__ret, name__local); a match arm graph that bypasses pending helper graphs; Enum.Variant accepted with a non-i32 type. (Step 1 hardening follow-up)
- supply_chain.py: provenance() trusted lock_sha256 unchecked (HIGH) — Step 1 in progress.

## Medium/low (recorded, no fix yet)
- (add further medium/low audit items here as they are reported; do not fix without repro+test)
