# Audit backlog (medium/low) — record only, not fixed

This file records reported audit items not fixed in the hardening PR series. Each item needs reproduction before any fix.

## Step 1 follow-ups (reported)
- core.load_module: string argument can be read as a file path when it exists (CLI depends on this) — decide safe contract. Size checked only after encoding was mitigated by #699 (early char-count guard); path-as-string behavior remains by design/risk.
- text.py: handle/fails body reading caller nodes (scope leak) — needs precise failing repro; handle lowering currently passes collected caller refs as inputs by design.
- text.py: id collisions `__ret`, `name__local` — REPRODUCED for `__ret`: a graph input named `__ret` collides with match helper internal node `__ret` (`duplicate node id __ret`). Fix not yet landed.
- text.py: `Enum.Variant` accepted with a non-i32 type — needs precise repro; match scrutinee type is already validated as i32.

## Medium/low (recorded, no fix yet)
- (add further medium/low audit items here as they are reported; do not fix without repro+test)
