# NOVA engineering journal

**Checkpoint date:** 2026-12-27  
**Base commit:** `7bb3770379df2a037c789fab1de6fc52487d5485`  
**Coverage status:** partial; this is a verified checkpoint, not a claim that the whole repository has been understood or fully audited.

## Current repository state

- Default branch: `main` at the base commit above.
- Open pull requests at checkpoint creation: none.
- Merged branches from PRs #268 and #269 were removed by the repository's branch-pruning workflow.
- The main-branch CI run for this commit (`52074958114`) was still running when this checkpoint was written; its result must be checked before claiming main is fully verified.

## Verified architecture slices inspected

- **Module loading and execution:** `src/nova/core.py` — module source dispatch for dictionaries, strings, and `Path` inputs; path probing; structured NOVA errors; interpreter execution and resource-limit behavior relevant to the reviewed fixes.
- **Command-line entry points:** `src/nova/cli.py`, `src/nova/conformance.py`, and `src/nova/contracts.py` — file/inline-JSON handling, fixture-directory validation, and contract-report loading.
- **Receipt boundary:** `src/nova/receipt.py` — receipt versions 0.1/0.2/0.3, including v0.3 trusted-base identities and explicit assumptions for the narrow `Trace.Write` path. The receipt does not prove host effects or external output.
- **Independent browser verification:** `web/nova-verify.mjs` — reviewed the supported scalar/array subset, `core.f64a.dot`, bounded matrix transpose/matmul, and fail-closed unsupported cases.
- **Documentation parity:** `docs/THREAT_MODEL.md`, `docs/support-matrix.md`, and `FINDINGS.md` were compared with the implementation for the receipt and browser-verifier claims.
- **CI and automation:** reviewed `.github/workflows/tests.yml`, `autopilot.yml`, `drain-stale-tests.yml`, `prune-merged-branches.yml`, `prune-superseded-dependabot.yml`, `repository-maintenance-trigger.yml`, and `sqrt-macos.yml`. The reusable maintenance workflow is pinned to a commit in `md1god/MD-automation`.

## Merged repairs and evidence

| PR | Merged result | Verified evidence |
|---|---|---|
| #266 | Normalize invalid inline-module path probes, including embedded NUL handling. | CI run 52069252071: 1,132 unit tests per Python version; interpreter/Python conformance 140/140; WASM 97/140 with 43 explicitly unsupported and 0 failed; reproducibility 20/20. |
| #267 | Reconcile threat-model claims with receipt v0.3 and current browser array/matrix support; add documentation regression tests. | CI run 52071754522 passed before merge. |
| #268 | Move `unittest.main()` after test definitions in ten test modules; add a repository-wide entry-point-order regression test. | CI run 52073139130: 1,135 unit tests on Python 3.10/3.12/3.13 (5 skipped per run); interpreter/Python 140/140; WASM 97/140 (43 unsupported, 0 failed); reproducibility 20/20; x64 and ARM64 f64 oracles passed. |
| #269 | Normalize invalid filesystem-path errors across loader, CLI, conformance, and contracts entry points; protect large and whitespace-prefixed inline JSON from path probing. | CI run 52074040806: 1,141 unit tests on Python 3.10/3.12/3.13 (5 skipped per run); interpreter/Python 140/140; WASM 97/140 (43 unsupported, 0 failed); reproducibility 20/20; x64 and ARM64 f64 oracles passed. |

For PR #269, the read-only security audit completed with actionlint and zizmor successful and Trivy reporting no HIGH/CRITICAL findings; GitGuardian also passed. The separate write-capable “Security and quality audit” job is intentionally skipped on pull-request events, so its result must not be described as a completed full write-capable audit.

## Coverage inventory

- Scanned the 96 pre-existing `tests/test_*.py` modules for `unittest.main()` guards that appeared before later test definitions; ten affected modules were corrected and are now covered by `tests/test_unittest_entrypoint_order.py`.
- Inspected the changed source, tests, documentation, and workflow files for PRs #266–#269, including the affected call paths between the loader and CLI entry points.
- Reviewed the workflow's read-only PR security-audit behavior and the repository's branch-pruning behavior.
- **Not yet complete:** a full file-by-file inspection of every source module, all callers/data flows, all dependency versions, all deployment/infrastructure surfaces, and complete cross-backend call-graph analysis. Do not mark the repository as fully understood on the basis of this checkpoint.

## Security and automation boundary

- No repository secrets or provider credentials were read, printed, or committed during this work.
- The repository's separate `.github/workflows/autopilot.yml` is configured to run OpenCode with external provider API-key secrets. It is a pre-existing automation path, distinct from the GitHub-connected repository work recorded here; this session did not directly invoke those provider APIs. The main CI workflow has an existing post-success dispatch to that autopilot, so any such automatic dispatch should be tracked separately.
- The PR security audit is read-only. Its success indicates the configured scanners completed; it is not a substitute for an independent penetration test or a full human security review.

## Known limits and next inspection targets

1. **WASM parity:** 43 of 140 conformance cases remain explicitly unsupported by the WASM backend. They are not passes; preserve fail-closed behavior until a reviewed implementation and resource contract exist.
2. **Archive and tensor boundaries:** continue tracing `src/nova/archive.py` and `src/nova/tensor.py` through callers, validation, resource limits, and tests.
3. **Backend parity:** inspect `src/nova/wasm.py` and `src/nova/pybackend.py` against the interpreter for errors, limits, control flow, and receipt behavior.
4. **Host-enforced sandbox:** the current source tree did not contain `src/nova/sandbox.py` or `tools/nova_sandbox.py`; reconcile that observation with the sandbox roadmap item before treating host isolation as implemented.
5. **Roadmap freshness:** `docs/ROADMAP-PROGRESS.md` has a 2026-12-25 snapshot and should be reconciled against the current main branch before its statuses are treated as current.

## Resume rule

Resume from the next inspection target above. Update this journal only with verified findings, exact commit/run references, and explicit blockers. Keep the coverage status partial until the repository inventory and critical execution paths have actually been completed.
