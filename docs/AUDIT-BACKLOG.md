# Audit backlog (medium/low) — record only, not fixed

This file records reported audit items not fixed in the hardening PR series. Each item needs reproduction before any fix.

## Step 1 follow-ups (reported)
- core.load_module: string argument can be read as a file path when it exists (CLI depends on this) — decide safe contract. Size checked only after encoding was mitigated by #699 (early char-count guard); path-as-string behavior remains by design/risk.
- text.py: handle/fails body reading caller nodes (scope leak) — needs precise failing repro; handle lowering currently passes collected caller refs as inputs by design.
- text.py: id collisions `__ret`, `name__local` — `__ret` fixed in #714: helper ret id now loops until unused (`_helper_ret_id`), covering match arm/decide and handle helpers; regression test uses graph inputs `__ret` and `__ret_2`. `name__local` still needs precise repro.
- text.py: `Enum.Variant` accepted with a non-i32 type — needs precise repro; match scrutinee type is already validated as i32.

## Medium/low (recorded, no fix yet)
- (add further medium/low audit items here as they are reported; do not fix without repro+test)
