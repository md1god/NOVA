# S2-3-BROWSER-DET-STATS

## Acceptance criteria
- [x] Browser verifier registers and replays core.f64a.var.sample, core.f64a.std.sample, core.f64a.append, core.f64a.corr.pearson, and core.stats.cohens_d.
- [x] Python-vs-browser receipt parity passes for representative deterministic cases (including large-magnitude Pearson scaling path).
- [x] Existing unsupported-case browser test remains meaningful (PRNG stat still unsupported).
- [x] PRNG-dependent stats and WASM remain unsupported; S2-3 stays partial.

## Evidence
- Codespace humble-invention-97xqqwggw5jv37w9r (/workspaces/NOVA), branch agent/cs/s2-3-browser-det-stats2.
- Failing-first: new browser test failed as unsupported before implementation.
- After implementation: 
ode --check web/nova-verify.mjs OK; PYTHONPATH=src:tests python3 -m unittest tests.test_browser_verifier -> 31 tests OK.

## Limits
- Deterministic subset only; PRNG-dependent statistical operations and WASM remain unsupported.
- Finite receipt-equivalence evidence only; not a formal numeric proof.

STATUS: partial
