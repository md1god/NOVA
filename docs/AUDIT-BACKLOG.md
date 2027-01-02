# Audit backlog (medium/low) — record only, not fixed

This file records reported audit items not fixed in the hardening PR series. Each item needs reproduction before any fix.

## Step 1 follow-ups (reported)
- core.load_module: string argument can be read as a file path when it exists (CLI depends on this) — decide safe contract. Size checked only after encoding was mitigated by #699 (early char-count guard); path-as-string behavior remains by design/risk.
- text.py: handle/fails body reading caller nodes (scope leak) — not reproduced: `_check_fn` rejects caller node references in both plain and `fails` fn bodies; regression `test_fails_fn_body_cannot_read_caller_nodes` locks it in. Handler arm expressions are caller-side by design. Reopen only with a concrete bypass repro.
- text.py: id collisions `__ret`, `name__local` — `__ret` fixed in #714 (`_helper_ret_id` loop); `name__local` fixed in #719 (`_helper_local_id` loop for inlined fn locals and handle prelude; regression with caller node `call__tmp`).
- text.py: `Enum.Variant` accepted with a non-i32 type — reproduced (`i64`/`f64` parsed and executed; `bool`/`str`/`bytes` failed only at runtime); fixed in #720 so parser rejects non-i32 enum variant declarations. Fail-guard condition type is also validated as `bool` in #721.

## Medium/low (recorded, no fix yet)
- (add further medium/low audit items here as they are reported; do not fix without repro+test)
