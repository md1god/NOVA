# S0-4 Independent Verifier Prototype (C13 direction)

**Status:** prototype artifact only (no merge, no closure claim)  
**Branch/worktree:** `feat/s0-4-independent-verifier-prototype-2026-12-25` / `C:\Users\DiDo\nova-agent-s04v`  
**Owned files:** `tools/independent_verifier.py`, `tests/test_independent_verifier.py`, this doc.

## What this is

A minimal, standalone receipt verifier prototype for the S0-4 direction. It is
implemented as its own Python script with **no imports from the `nova` package**
and **no shared NOVA semantic helper code**.

It reimplements only a tiny subset needed for a defensible prototype:

- canonical JSON serialization + SHA-256 digest (black-box compatible with the
  observed NOVA receipt digest behavior for the JSON types used here)
- structural receipt checks (format, required/unknown top-level fields,
  backends exactness, digest-key presence, digest value recomputation, basic
  module/graph shape)
- a narrow replay subset for supported ops only: `core.input`, `core.const`,
  `core.i32.add.checked`, `core.i32.sub.checked`, `core.i32.mul.checked`,
  `core.i32.gt`, `core.i32.eq`, `core.i32.trace` (passthrough), plus simple
  ensure/require contract evaluation over boolean node ids
- a `check-dir` / `--check-dir` CLI that scans receipt JSON files and reports
  per-file `PASS` / `FAIL` / `SKIP(reason)` with a summary count

## What it verifies (evidence)

Tests (`tests/test_independent_verifier.py`, 18 passing) compare verifier
outcomes on selected cases:

- **PASS (full replay + digest/structure):** real-shaped v0.1 arithmetic receipts
  (`core.i32.add/sub/mul.checked`, `core.i32.eq`), including the add case
  (x=40,y=2 -> sum=42).
- **PASS (full replay + digest/structure):** real-shaped v0.3 trace receipts
  (effect assumption + trace passthrough), including a trace+ensure contract
  case with `holds` and `violated` outcomes.
- **SKIP (digest+structure only):** a receipt whose op is outside the supported
  replay subset is reported as `SKIP` with reason (not a false PASS).
- **PASS (digest+structure; replay skipped as unsupported):** all 6 saved
  repository v0.1 example receipts under `examples/**/**/*.receipt.json`
  (`iris`, `diabetes`, `muqattaat`, `pooled`, `stage1_discovery`,
  `stage2_holdout`). These contain ops outside the prototype replay subset, so
  replay is explicitly skipped; this is not full semantic replay.
- **FAIL (expected):** tampered result (digest mismatch), tampered result with a
  recomputed digest (replay detects non-reproduction), tampered input (digest
  mismatch), unknown top-level field, bad `backends`, malformed/garbage inputs
  (no crash), and v0.3 tampered assumptions with recomputed digest (replay
  detects assumption mismatch). CLI returns exit code 0/1/2 for
  verified/failed/error.

## C13 independence limits (explicit)

This prototype is **not** C13 closure evidence.

- **Same language:** Python is used (same as NOVA reference). C13 allows this,
  but it means the result is weaker than a different-language/host
  reimplementation.
- **No shared semantic helper code:** the verifier does not import `nova` and
  does not copy NOVA semantic helpers. It reimplements only the tiny subset
  above.
- **Not a full independent implementation:** only a narrow op subset is
  replayed; unsupported ops are skipped after digest/structure checks.
- **Not a second semantic oracle:** passing digest+structure without replay does
  not prove full semantic equivalence; it proves only the checked surface.
- **Not sufficient to close S0-1 or S0-4:** S0-1/S0-4 require stronger
  independent evidence than this minimal prototype. This artifact is a small,
  honest step in the S0-4 direction.

## How to run

```powershell
cd C:\Users\DiDo\nova-agent-s04v
py -3 -m unittest tests.test_independent_verifier -v
py -3 tools/independent_verifier.py verify examples/experiments/iris.receipt.json
py -3 tools/independent_verifier.py check-dir examples/experiments
# alias: py -3 tools/independent_verifier.py --check-dir examples/experiments
```

## Suggested follow-up (not done here)

- Add a second-language / different-host minimal verifier for the same subset.
- Extend replay subset only with explicit test vectors (no semantic helper
  sharing).
- Keep any ledger/policy update separate and evidence-gated (suggest in PR body
  only; no shared ledger edit in this prototype).
