# Repository Content Review (U0-1)

Date: 2026-12-29 (UTC)
Scope: real line/content review of repository areas previously checked only mechanically in `docs/audit/LEDGER.tsv` (tests, tools, docs, conformance, workflows, specs), plus examples and documented claims. Tree/module enumeration was already complete before this task.

## Method / evidence

Commands were run in Codespace `humble-invention-97xqqwggw5jv37w9r` on `/tmp/u0-1-review` (branch `agent/cs/u0-1-review`, base `origin/main`).

- Ledger inventory: `docs/audit/LEDGER.tsv` = 474 rows, all `audited`; category counts: tests 110, tools 15, docs 70, conformance 191, workflows 7, spec 1, examples 33, src 23, web 5, other 19.
- Workflows: line-by-line read of all 7 files under `.github/workflows/` (`autopilot.yml`, `drain-stale-tests.yml`, `prune-merged-branches.yml`, `prune-superseded-dependabot.yml`, `repository-maintenance-trigger.yml`, `sqrt-macos.yml`, `tests.yml`).
- Tools: line/content review of all 18 files under `tools/` (including `diff_guard.py`, `prune_superseded_dependabot.py`, `reproducibility_experiment.py`, `independent_verifier.py`, reference oracles, explorers, make_* helpers, `op_catalog.py`); `python3 -m py_compile tools/*.py` passed.
- Tests: AST/marker scan across `tests/test_*.py` (skip/xfail markers reviewed; all observed skips are environment-conditional: missing node, POSIX-only, symlink privilege, optional scipy). No unconditional skip/delete/weakening found. Existing test `tests/test_diff_guard.py` reviewed.
- Conformance/examples: actual load/parse check using `nova.text.parse_text` + `nova.core.load_module`; examples loaded/compiled except `examples/experiments/` (directory, expected). Conformance fixtures: 52 valid loaded, 91 invalid rejected by load/validation as expected for load-invalid cases; full conformance runner executed: `python3 -m nova.conformance conformance` => `143/143 cases conform on backend 'interpreter'`; `--backend python` => `143/143`; `--backend wasm` => `99/143 cases conform on backend 'wasm'; 44 skipped as unsupported by this backend (not counted as passes); 0 failed`.
- Docs/spec claims: README local links checked (0 missing). All JSON files parsed (`JSON_BAD 0`). README claim cross-check against actual conformance result found a stale current-status WASM count.
- Specs: `spec/NOVA-IR-v0.1.md` reviewed at ledger-claimed level (versioned IR spec; no code claim mismatch fixed in this task). No edits to `spec/` or `docs/spec/`.

## Findings

### Confirmed bug (fixed)
- **README stale WASM conformance claim (current-status text).** `README.md` line 324 claimed: "The WASM backend currently conforms on 93/129 corpus cases; 36 unsupported cases are explicitly skipped..." Actual current result on this codebase is `99/143 conform; 44 skipped; 0 failed` (`python3 -m nova.conformance conformance --backend wasm`). Fixed with failing test first: added `tests/test_readme_claims.py` (fails before fix, passes after). Historical dated baseline entries (2026-12-23 snapshot lines) were not rewritten.

### Noted, not changed (overlap / non-bug / blocked)
- **`autopilot.yml` chain step only checks the last commit for `auto(`**. This is SPRINT v3 step 2 and is owned by the active stage-gating PR/branch (`agent/cs/stage-gating-v3`, touches `.github/workflows/autopilot.yml`); not edited here.
- **`repository-maintenance-trigger.yml` delegates to external reusable workflow** (`md1god/MD-automation/...@bff3fb4...`) with write permissions. Supply-chain/trust surface is visible and SHA-pinned; no confirmed bug, recorded as review note.
- **Ledger "load_module OK" for invalid conformance fixtures** is mechanically true for load-phase checks but incomplete as behavioral evidence; actual invalid-fixture behavior is execution/validation-error based and is covered by the conformance runner (143/143 pass). No fixture/content bug found.
- **Skip markers in tests** are environment-conditional (node absent, POSIX/symlink privilege, optional SciPy). They are not unconditional weakening.
- **No confirmed bugs fixed in `src/nova/runtime/*` or `web/nova-verify.mjs`** (S2-1 / overlap avoidance). None observed during this review.

## Category summary

| Category | Review performed | Result |
|---|---|---|
| workflows (7) | line-by-line read, trigger/permission/concurrency/secret-use review | no confirmed bug; autopilot chain-step overlap noted |
| tools (18) | line/content review + py_compile | no confirmed code bug fixed; scripts behave as documented |
| tests (110) | skip/assert heuristic scan + targeted reads | no unconditional skips/weakening found; environment-conditional skips documented |
| docs (70) | README link/claim check; targeted claim-vs-code checks | 1 stale current WASM claim fixed |
| conformance (191) | load/parse + actual conformance runner (interpreter/python/wasm) | 143/143 interpreter+python; 99/143 wasm pass + 44 unsupported skip, 0 fail |
| spec (1) | content review (read-only) | no confirmed bug |
| examples (33 files/dirs) | parse/load/compile check | loadable/compilable as expected |

## Limits
- This review did not line-read every test body for semantic intent beyond automated scans + targeted reads; it did verify no unconditional skips and no obvious assert-free test bodies beyond heuristic false positives.
- No changes to `spec/` or `docs/spec/`.
- No overlap edits to stage-gating/autopilot workflow, S2-1 runtime files, or U1-4 areas.

