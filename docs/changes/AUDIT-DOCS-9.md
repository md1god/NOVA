# AUDIT-DOCS-9

## Acceptance criteria
- [x] Remaining 2 `pending` ledger files (`README.md`, `FINDINGS.md`) audited with evidence.
- [x] Both files reviewed line-by-line in chunks; no confirmed runtime/code bug.
- [x] Malformed ASCII question-mark Arabic placeholders in recent audit-log entries restored to valid UTF-8 English/Arabic text.
- [x] Stale cross-document status statements found during review corrected (browser deterministic-statistics support, control flow, receipt signing, loop matrix, historical baselines, table structure).
- [x] `docs/audit/LEDGER.tsv` updated; pending count is 0.

## Evidence
- Audited snapshots reviewed from `origin/main` at `d9bd1a352712f9b2f5c91694f4c435ef7df22cf8`:
  - `README.md` (1704 lines, blob `16ea0e021b0852f24e1c62ae2d86b968755fa74d`; +2 lines for the new audit-log entry in this PR)
  - `FINDINGS.md` (876 lines, blob `896ff6dfb11599379fab2f446a5d10a5d1a694d0`)
- Encoding/structure checks: no U+FFFD characters and no disallowed control characters in changed docs; no malformed question-mark placeholder runs remain in README/FINDINGS; UTF-8 without BOM; `docs/FEATURE-STATUS.json` parses as JSON.
- Corrections:
  - Restored 27 README audit-log Arabic halves and 15 FINDINGS table Arabic halves from literal ASCII question-mark placeholder runs to real Arabic text.
  - README: fixed broken `ROADMAP-UNIVERSAL.md` link to `docs/ROADMAP-UNIVERSAL.md`; fixed hourly vs six-hour autopilot wording; fixed stray punctuation/backtick; corrected stale control-flow, receipt-signing, and browser-statistics statements (English and Arabic); marked old 2026-12-23 CI/baseline claims as historical snapshots; corrected the loop support-matrix sentence.
  - FINDINGS: reconciled the stale S2-4 sentence; updated browser deterministic-statistics support (`fisher_exact`, `chi_square`); removed a blank line that split the Discovered table.
  - `docs/support-matrix.md`, `docs/FEATURE-STATUS.json`, `docs/THREAT_MODEL.md`, `docs/roadmap.md`, and `docs/ROADMAP-PROGRESS.md`: aligned browser deterministic statistics (`fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`) with the browser verifier and tests; PRNG-dependent statistics and WASM remain unsupported. The feature-status snapshot date is refreshed to 2026-12-29.
- Documentation/structure checks (codespace): `python3 -m unittest tests.test_docs_hygiene tests.test_wasm_support_docs tests.test_threat_model_doc tests.test_s0_3_naming_audit`; JSON parse; `python3 tools/diff_guard.py` (docs-only diff, no assertion/contract hits).
- Autopilot observation: run `52446069790` remained `in_progress`; no completion claimed.

STATUS: complete
