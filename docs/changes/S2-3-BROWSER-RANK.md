# S2-3-BROWSER-RANK

## Acceptance criteria
- [x] Browser verifier registers and replays \core.f64a.rank\, \core.f64a.corr.spearman\, \core.stats.scan.corr.r\, and \core.stats.scan.spearman.r\.
- [x] Browser output matches Python receipts on deterministic seeded/edge cases (ties, inverse order, large-magnitude scaling path, row-major scan columns).
- [x] Invalid inputs fail closed (empty rank, length mismatch/constant Spearman input, invalid scan shape/columns).
- [x] PRNG-dependent stats and WASM remain unsupported; S2-3 stays partial.

## Evidence
- Implementation: \web/nova-verify.mjs\ adds OPS entries and JS implementations for rank average, Pearson/Spearman correlation (with Python-matching normal-path and scaling fallback using exact-sum units), and row-major scan r/spearman-r.
- Tests (Codespace \humble-invention-97xqqwggw5jv37w9r\, branch \gent/cs/s2-3-browser-rank-spearman\):
  - Failing-first: the 3 new browser tests failed as \unsupported\ before implementation.
  - After implementation: \PYTHONPATH=src:tests python3 -m unittest tests.test_browser_verifier.BrowserVerifierTests.test_rank_and_spearman_match_python_reference_in_browser tests.test_browser_verifier.BrowserVerifierTests.test_scan_corr_and_spearman_r_match_python_reference_in_browser tests.test_browser_verifier.BrowserVerifierTests.test_rank_spearman_scan_invalid_inputs_fail_closed_in_browser\ → OK.
  - \
ode --check web/nova-verify.mjs\ → OK.
- Docs updated: \README.md\, \FINDINGS.md\, \docs/support-matrix.md\, \docs/THREAT_MODEL.md\, \docs/FEATURE-STATUS.json\, \docs/ROADMAP-PROGRESS.md\, \docs/roadmap.md\, \docs/orchestration/task-registry.json\.

## Limits
- S2-3 remains partial: PRNG-dependent statistical operations (permutation/bootstrap/scan p-values, etc.) and WASM support remain outstanding.
- This is a finite browser/Python receipt-equivalence slice, not a formal proof of universal numeric equivalence.

STATUS: partial
