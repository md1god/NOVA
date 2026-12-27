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
| #272 | Require exact recomputation of corrected p-values before alpha-based Finding decisions; prevent tolerance-based threshold crossing. | CI run 52078167553: 1,147 unit tests per Python 3.10/3.12/3.13 (5 skipped); interpreter/Python 140/140; WASM 97 supported + 43 explicitly unsupported, 0 failed; x64/ARM64 f64 oracles, read-only audit, and GitGuardian passed. |
| #273 | Make Dimension exponent storage immutable, fix immutable-value deletion errors, and preserve pickle compatibility. | CI run 52079834217: 1,150 unit tests per Python 3.10/3.12/3.13 (5 skipped); interpreter/Python 140/140; WASM 97 supported + 43 explicitly unsupported, 0 failed; x64/ARM64 f64 oracles, read-only audit, and GitGuardian passed. Merged as `61f3c85bc5ec8c42f51f73efc64d9046154f6bed`. |

For PR #269, the read-only security audit completed with actionlint and zizmor successful and Trivy reporting no HIGH/CRITICAL findings; GitGuardian also passed. The separate write-capable “Security and quality audit” job is intentionally skipped on pull-request events, so its result must not be described as a completed full write-capable audit.

## Coverage inventory

- Scanned the 96 pre-existing `tests/test_*.py` modules for `unittest.main()` guards that appeared before later test definitions; ten affected modules were corrected and are now covered by `tests/test_unittest_entrypoint_order.py`.
- Inspected the changed source, tests, documentation, and workflow files for PRs #266–#269, including the affected call paths between the loader and CLI entry points.
- Reviewed the workflow's read-only PR security-audit behavior and the repository's branch-pruning behavior.
- **Not yet complete:** a full file-by-file inspection of every source module, all callers/data flows, all dependency versions, all deployment/infrastructure surfaces, and complete cross-backend call-graph analysis. Do not mark the repository as fully understood on the basis of this checkpoint.

## Security and automation boundary

- No repository secrets or provider credentials were read, printed, or committed during this work.
- The repository's separate `.github/workflows/autopilot.yml` runs OpenCode with external provider API-key secrets. To honor browser-only execution for this work, external-provider execution is now manual-only and requires both `NOVA_AUTOPILOT_ENABLED=true` and an explicit `workflow_dispatch` boolean input `enable_external_provider=true` (default false); the hourly schedule and main-CI dispatch were removed. When the gate is not explicitly satisfied, no OpenCode process or provider-key environment is started. This session did not read or use provider keys. Pre-existing runs (`52075897294` in progress and `52077656026` queued) were dispatched by the old workflow before the gate was added; the connected GitHub tools do not expose workflow-run cancellation, so both outcomes must be tracked separately.
- The PR security audit is read-only. Its success indicates the configured scanners completed; it is not a substitute for an independent penetration test or a full human security review.

## Known limits and next inspection targets

1. **WASM parity:** 43 of 140 conformance cases remain explicitly unsupported by the WASM backend. They are not passes; preserve fail-closed behavior until a reviewed implementation and resource contract exist.
2. **Archive and tensor boundaries:** continue tracing `src/nova/archive.py` and `src/nova/tensor.py` through callers, validation, resource limits, and tests.
3. **Backend parity:** inspect `src/nova/wasm.py` and `src/nova/pybackend.py` against the interpreter for errors, limits, control flow, and receipt behavior.
4. **Host-enforced sandbox:** the current source tree did not contain `src/nova/sandbox.py` or `tools/nova_sandbox.py`; reconcile that observation with the sandbox roadmap item before treating host isolation as implemented.
5. **Roadmap freshness:** `docs/ROADMAP-PROGRESS.md` has a 2026-12-25 snapshot and should be reconciled against the current main branch before its statuses are treated as current.

## Resume rule

Resume from the next inspection target above. Update this journal only with verified findings, exact commit/run references, and explicit blockers. Keep the coverage status partial until the repository inventory and critical execution paths have actually been completed.

## Follow-up checkpoint — 2026-12-27

**Main base inspected:** `991aa8f81691ada6d39a6c49350675446b30a05e` (PR #271 merged). Coverage remains partial; no claim of complete repository understanding is made.

### Additional verified inspection slices

- **Archive and tensor data flow:** `src/nova/archive.py`, `src/nova/tensor.py`, `src/nova/obs.py` and `tests/test_archive_bridge.py`, `tests/test_tensor_runtime.py`, `tests/test_x3_tensor_contract.py`. Traced record parsing, duplicate/forbidden JSON keys, depth and byte caps, archive binding paths, exact f64 graph-binding checks, tensor shape/cell limits, and the documented round-to-nearest-even conversion boundary for tensor f64 values.
- **Backend parity:** `src/nova/wasm.py`, `src/nova/pybackend.py`, `src/nova/loops.py`, `src/nova/regions.py`, plus `tests/test_wasm.py` and `tests/test_pybackend.py`. Confirmed scalar u64 WASM support via unsigned i64 opcodes; shared loop/region state sets still exclude u64. PR #271 corrected the manifest and support matrices and added `tests/test_wasm_support_docs.py`.
- **Archive/receipt/experiment validators:** `src/nova/obs.py`, `src/nova/receipt.py`, `src/nova/experiment.py`, and their direct test suites. Confirmed the archive parser's preflight token guard, duplicate-key rejection, bounded depth/record/archive sizes, receipt v0.3 assumption validation, and experiment/finding schema checks.
- **Entry points and shared JSON guard:** `src/nova/cli.py`, `src/nova/json_limits.py`, `pyproject.toml`, and relevant CLI/preflight tests. Confirmed repeatable input duplicate checks, inline JSON path-probe bypass, and shared token-count preflight before JSON object construction.

### Confirmed issue resolved in PR #272

- `src/nova/experiment.py::_same_float` accepted corrected p-values within an absolute tolerance of `1e-12`. Since `validate_finding` used the supplied corrected values for the alpha decision, a Bonferroni result of `0.0500000000005` could be supplied as `0.05` and incorrectly validate a `supported` finding at alpha `0.05`.
- PR #272 removed the tolerance and requires exact binary64 equality with the recomputed correction. `tests/test_experiment.py` covers the threshold-crossing case and preserves an exact-alpha positive case. PR #272's complete Python 3.10/3.12/3.13, x64/ARM64, read-only security, and GitGuardian checks succeeded before merge; post-merge main CI run `52079403910` completed SUCCESS.

- **External AI workflow boundary:** `.github/workflows/autopilot.yml` is manual-only, requires both `vars.NOVA_AUTOPILOT_ENABLED == 'true'` and `inputs.enable_external_provider == true`, and defaults that input to false. The hourly schedule and main-CI dispatch were removed. Pre-existing runs `52075897294` and `52077656026` were active/queued at the time of this earlier checkpoint; PR #274's cleanup later cancelled both (see the verified run evidence below).

### Current integration state at checkpoint creation

- Main commit: `991aa8f81691ada6d39a6c49350675446b30a05e`.
- PR #271 is merged. The branch-pruning workflow and post-merge main CI were running at checkpoint time; verify their completion separately.
- Current repair branch: `fix/exact-finding-correction-validation` (to be followed through PR, CI, and merge).

### Next unresolved work

1. Complete the strict p-value correction validation PR and verify its full Python/CI matrix.
2. Continue file-by-file inspection of remaining `src/nova/` modules and their callers/tests; current inspection is targeted, not comprehensive.
3. Reconcile `docs/ROADMAP-PROGRESS.md` with the current main commit.
4. Continue security review of the untrusted-input boundaries and external workflow/deployment configuration.



## Follow-up checkpoint — 2026-12-27 (post-PR #272)

**Main commit at this checkpoint:** `06784ae008c26bba146e42a0c67d4fef5a2bb1f8`. PR #272 was merged. Its post-merge main CI run `52079403910` subsequently completed SUCCESS, including Python 3.10/3.12/3.13 and Pages deployment. PR #273 then merged the Dimension immutability repair at `61f3c85bc5ec8c42f51f73efc64d9046154f6bed`; see the follow-up checkpoint below.

### Additional source/call-path inspection

- Reviewed `src/nova/numeric.py` and its core dispatch/limits in `src/nova/core.py`: finite f64 normalization, bounded arrays, deterministic SplitMix64 sampling, permutation/bootstrap work guards, exact-rational Fisher/chi-square paths, p-adjustment, and bounded matrix operations. The operation registry and interpreter dispatch route typed arguments through the shared numeric evaluator; Python compiled backend parity is covered by the corresponding suites.
- Reviewed `src/nova/int64.py`, `src/nova/uint64.py`, and `src/nova/bytes.py` against `tests/test_i64.py`, `tests/test_u64.py`, and `tests/test_bytes.py`. Core validates operation signatures and input ranges before dispatch; arithmetic evaluators perform checked range/cast/division behavior. Bytes values normalize to immutable tuples and concat enforces the array limit; WASM rejects bytes explicitly.
- Reviewed `src/nova/text.py` against `tests/test_text.py`: UTF-8 source-byte and physical-line caps, bounded repeat expansion/work/depth, bounded array literal and argument counts, string-aware comment stripping, and semantic validation delegation to Core.
- Reviewed `src/nova/errors.py`, `src/nova/units.py`, `pyproject.toml`, and `tests/test_units.py`. Units remain a library layer and are not Core graph operations.

### Confirmed issue resolved in PR #273

- `Dimension` claimed immutability but stored exponents in a mutable private dict. Mutating `dimension._exponents` changed equality/hash state after construction, violating the class's own immutable-value invariant. The shared `_Immutable.__delattr__ = __setattr__` alias also had the wrong call signature, leaking `TypeError` rather than the intended `AttributeError` on deletion.
- PR #273 stores exponents in `MappingProxyType`, gives deletion its own correctly shaped method, and adds hash/equality stability, deletion, and pickle round-trip regressions across Dimension, Unit, Quantity, and Measurement. It is merged at `61f3c85bc5ec8c42f51f73efc64d9046154f6bed`; full PR CI passed as detailed below.

### Automation follow-up

- PR #272's merge removed its open PR and its merged branch was subsequently pruned.
- Legacy OpenCode runs `52075897294` and `52077656026` were created before the manual-only/two-opt-in gate. PR #274 adds repository-native cleanup; verified workflow run `52080106395` explicitly cancelled both superseded runs, and fresh REST reads confirmed both are `completed/cancelled`. No provider credentials were read or used.

### Coverage status and next targets

- Coverage remains partial. No claim of complete repository understanding or production security sign-off is made.
- Next inspect `src/nova/contracts.py` recursive constraint extraction for stack-depth and repeated-DAG work amplification; then reconcile the stale roadmap ledger and continue through remaining Core/backend/deployment call paths.


## Follow-up checkpoint — PR #273 merge and PR #274 validation

- PR #273 is merged at `61f3c85bc5ec8c42f51f73efc64d9046154f6bed`. Its final PR CI run `52079834217` completed SUCCESS: Python 3.10, 3.12, and 3.13 each ran 1,150 tests (5 optional skips); interpreter and Python backend each passed 140/140; WASM passed 97 supported cases, 43 explicitly unsupported cases were skipped, and 0 failed; x64/ARM64 f64 oracles, read-only PR security audit, and GitGuardian succeeded. The write-capable security/quality audit was skipped on the PR event and is not claimed as run.
- The Dimension fix wraps internal exponents in `MappingProxyType`, fixes the shared immutable deletion hook, and adds hash/equality stability, deletion, and pickle round-trip tests. The public `exponents` property remains a defensive dict copy; `Dimension.__reduce__` preserves serialization.
- Post-merge main CI run `52081061327` completed SUCCESS on the PR #273 merge commit: Python 3.10/3.12/3.13 each ran 1,150 tests (5 optional skips); interpreter/Python each 140/140; WASM 97 supported + 43 explicitly unsupported + 0 failed; x64/ARM64 f64 oracles passed; Pages deploy completed successfully.
- PR #274's original head `5ae5092df78088539d8f032bda08994545d6cc3d` passed CI run `52080225200`: 1,148 unit tests on each Python 3.10/3.12/3.13 (5 optional skips), interpreter/Python 140/140, WASM 97 supported + 43 explicitly unsupported + 0 failed, and both x64/ARM64 oracles. Read-only security audit and GitGuardian passed. These results predate the base update and are not substituted for checks on the refreshed head.
- PR #274 was rebased onto current main `61f3c85bc5ec8c42f51f73efc64d9046154f6bed` by rebuilding its tree and moving the branch ref with an expected-SHA lease. The docs were reconciled with PR #273 and the final branch head is `e1c06807532b830ff238d048a227357d24bfa906`; compare is ahead 1 / behind 0 and GitHub reports mergeable true. Current-head CI run `52081612172` completed SUCCESS: Python 3.10/3.12/3.13 each ran 1,151 tests (5 optional skips); interpreter/Python each 140/140; WASM 97 supported + 43 explicitly unsupported + 0 failed; x64/ARM64 f64 oracles passed. Read-only security audit run `52081612600` and GitGuardian passed; the write-capable security/quality audit was skipped by its PR-event condition.
- The PR #274 workflow change already executed successfully on branch push in run `52080106395` and cancelled both stale pre-gate Autopilot runs. Current-main manual runs remain preserved by the SHA check and two explicit opt-ins.

### Next verified work

1. Recheck PR #274's current head/check-run state, then merge it; all required CI and read-only security checks have passed on the docs-synced head.
2. Continue the untrusted-input review of `src/nova/contracts.py`: its recursive constraint extraction can exceed Python's recursion limit on a valid deeply nested boolean precondition. Replace recursion with a bounded/visited iterative traversal and add a regression test before merge.
3. Reconcile `docs/ROADMAP-PROGRESS.md` against current main; its 2026-12-25 snapshot is stale.
4. Continue the remaining file-by-file inspection; coverage is still partial and no production security sign-off is claimed.


## Follow-up checkpoint — PR #274 merged and contract proof hardening

- PR #274 merged to `main` as `567a8154d11f9578e8c2966be97319d342602b5e`. It adds a repository-native stale-autopilot drain that cancels only queued/active runs on superseded main SHAs and preserves current-main manual runs behind both explicit opt-ins. Verified both legacy runs `52075897294` and `52077656026` completed/cancelled. PR CI on head `38046ed761c40de53b37a3aa05d7ca8e104a1455` passed Python 3.10/3.12/3.13, x64/ARM64 f64 oracles, read-only security audit, and GitGuardian. The write-capable audit and deploy were skipped on the PR event; no claim is made that they ran.

### Confirmed contract-analysis defect under repair

- `src/nova/contracts.py::_extract_constraints` recursively follows `not`, positive `and`, and negative `or` precondition nodes. The graph validator already enforces acyclicity and node limits, but a valid deep boolean chain can exceed Python's recursion limit. Shared boolean DAG nodes can also be revisited exponentially.
- Repair on branch `fix/iterative-contract-constraint-walk`: replace recursion with an explicit stack and a visited set keyed by `(node_id, polarity)`. This preserves polarity-sensitive sound constraint extraction while bounding traversal by the validated graph's nodes/edges. Regression tests cover a 1,200-node NOT chain and an 80-level shared AND DAG.

### Next unresolved work

1. Run focused contract tests and full CI on the iterative traversal change; inspect the exact diff before merge.
2. Reconcile `docs/ROADMAP-PROGRESS.md` against current main; its baseline SHA and 2026-12-25 snapshot are stale.
3. Continue the remaining untrusted-input review, including graph/region nesting and CLI/file boundaries. Repository coverage remains partial.


## Follow-up checkpoint — PR #275 merged; shared-precondition DAG optimization

- PR #275 merged to `main` as `42f664edbbecb5462fe97d2ac34a9d622c05db16`. PR CI run `52104288920` passed Python 3.10/3.12/3.13 with 1,153 tests per version (5 optional skips); interpreter/Python 140/140; WASM 97 supported + 43 explicitly unsupported, 0 failed; x64/ARM64 f64 oracles; read-only security audit; and GitGuardian. The two regressions for 1,200 NOT nodes and an 80-level shared AND DAG passed on all Python versions. The PR-event write-capable audit and deploy were skipped. Post-merge main CI run `52105239885` was queued at this checkpoint and must be verified separately.
- Follow-up inspection identified a second-order amplification case: the visited set was local to each `requires` root, so multiple preconditions sharing the same large boolean DAG could still cause repeated traversal. Branch `perf/share-contract-constraint-visits` shares one polarity-aware visited set across all precondition roots in a graph. A regression checks a shared comparison referenced by 64 distinct roots is processed once.

### Next unresolved work

1. Validate and merge the shared-precondition traversal optimization only after full CI and security checks pass.
2. Reconcile the stale `docs/ROADMAP-PROGRESS.md` snapshot against the current main commit and update the S5-1 test evidence count.
3. Continue untrusted-input and backend call-path inspection; repository coverage remains partial.


## Follow-up checkpoint — PRs #276 and #277 merged; roadmap reconciled

- **PR #276** merged to `main` as `4cea54be7ca41bced3ba74177acec092cd7afc76`. The polarity-aware visited set is shared across every `requires` root in one graph, so common subexpressions are traversed once per state. Its regression asserts a shared input-vs-constant comparison is applied once across 64 distinct precondition roots. PR CI run `52106132840` passed Python 3.10/3.12/3.13 with 1,154 tests per version (5 optional skips); interpreter/Python 140/140; WASM 97 supported + 43 explicitly unsupported, 0 failed; x64/ARM64 oracles; read-only security audit; and GitGuardian. The initial PR attempt exposed a malformed escaped-newline fixture in the new test; this was corrected on the PR branch before the successful run. The write-capable audit and deploy were skipped on the PR event.
- **PR #277** merged to `main` as `f471c915944b58f3446081c04722c9c12d647e26`. It removes unsafe `git worktree prune` from task creation, locks new worktrees, and uses double-force removal/re-registration for stale or locked worktree paths. The regression hides a running task's worktree, creates another task, restores the path, and verifies the original fork point and retry behavior. PR CI run `52106620648` passed Python 3.10/3.12/3.13 with 1,154 tests per version (5 optional skips); interpreter/Python 140/140; WASM 97 supported + 43 explicitly unsupported, 0 failed; x64/ARM64 oracles; read-only security audit; and GitGuardian. The write-capable audit and deploy were skipped on the PR event. This change does not re-enable the external-provider autopilot; #272's two explicit opt-ins remain required.
- **Main CI after PR #276** run `52107438298` was cancelled when the next main commit superseded it. **Main CI after PR #277** run `52107871550` was queued at this checkpoint; its final test/deploy result must be checked separately. No main-branch post-#277 green result is claimed here.

### Roadmap reconciliation

- Updated `docs/ROADMAP-PROGRESS.md` scope baseline to `f471c915944b58f3446081c04722c9c12d647e26` and snapshot date to 2026-12-27.
- S5-1 remains DONE within its documented restricted subset. `tests/test_contract_proof.py` now contains 14 tests; the prover uses iterative, polarity-aware DAG traversal and shares visited states across all precondition roots. The 1,200-NOT, 80-level shared-AND, and 64-root shared-subexpression regressions are included.
- Repository inventory at this checkpoint: 493 Git tree entries, 22 Python files under `src/nova/`, and 107 test files. This is a discovery inventory, not evidence that every file has been deeply inspected. Overall coverage remains partial.

### Next unresolved work

1. Verify main CI run `52107871550` on the post-#277 main commit, including Pages deployment; record exact results.
2. Continue the untrusted-input and concurrency review of `tools/autopilot.py`, especially task-user worktree ownership, cancellation, retry, cleanup, and the manual-only external-provider boundary.
3. Continue file-by-file source/test/dependency inspection; repository coverage remains partial and no production security sign-off is claimed.


## Follow-up checkpoint — preserve Autopilot runs and extend the execution window

- Current main at the start of this change: `65dc4fbfaabd613ca120f4b1ff7f4fe43ab553b1` (PR #278 documentation reconciliation merged as that commit).
- **Confirmed root cause of repeated Autopilot cancellations:** PR #274 added a section to `.github/workflows/drain-stale-tests.yml` that listed `autopilot.yml` runs and cancelled every active run whose `head_sha` differed from current `main`. That condition is invalid for a long-lived multi-task workflow: successful task merges advance `main` while other isolated tasks are still working. The drain job log for run `52080106395` explicitly records cancelling runs `52077656026` and `52075897294` as superseded; both became `completed/cancelled`. This is the precise mechanism, not a speculative diagnosis.
- Removed all Autopilot enumeration/cancellation from the test-run janitor. The janitor now targets only `tests.yml`; its existing stale-test cleanup behavior is unchanged. Autopilot's own `concurrency.group: nova-autopilot` retains `cancel-in-progress: false`.
- Extended the manual Autopilot workflow's default work budget from 60 to 300 minutes, within its 355-minute job timeout. Existing six workers and two independent reviews remain unchanged; no unmeasured concurrency increase was introduced. The two independent opt-ins for external-provider execution remain intact; this change does not weaken the provider-credential/security gate.
- Updated `tests/test_autopilot_workflow_gate.py` to guard the janitor scope, current-SHA replacement-run check, `cancel-in-progress: false`, 300-minute default, and the unchanged dual opt-in.
- No Autopilot workflow run was active at inspection time. The workflow is enabled, but its current policy is manual dispatch plus `NOVA_AUTOPILOT_ENABLED=true` and `enable_external_provider=true`. The available GitHub connector does not expose a workflow-dispatch or repository-variable write action, so no new Autopilot run is claimed or fabricated here. No active run was cancelled during this work.
- Main CI run `52107871550` was still running at the checkpoint; x64 and ARM64 oracle jobs had passed, Python 3.12 had passed, and Python 3.10/3.13 unit-test jobs were still running. PR CI must validate this workflow/test change before merge.

### Next actions

1. Finish PR CI and read-only security review for the Autopilot preservation fix; merge only after required checks pass.
2. Verify the main CI run `52107871550` and Pages deployment.
3. Continue roadmap tasks in dependency order; current task registry contains 125 tasks. Do not cancel Autopilot runs merely because main advances.


- **Additional CI-janitor correction found during validation:** main run `52107871550` was cancelled by janitor run `52108556425` after PR #278 advanced `main` with documentation-only changes. Because `tests.yml` intentionally ignores Markdown-only changes, no replacement test run existed for the new main SHA. Updated the janitor to cancel a superseded test run only when a non-cancelled run for the current main SHA exists; the existing 25-minute orphan timeout remains for same-SHA runs. Added a regression assertion for this replacement-run guard. This preserves useful code-validation evidence across docs-only commits without retaining obsolete test runs after a replacement exists.


### PR #280 CI regression correction

- The first PR #280 CI run (`52108856097`) exposed one stale test, `test_stale_pre_gate_autopilot_runs_are_drained_but_current_main_is_preserved`, which still asserted that the janitor should enumerate and cancel old Autopilot runs. This expectation contradicted the newly verified root cause and the fix's safety invariant.
- Updated `tests/test_autopilot_workflow_gate.py` to assert that the janitor targets `tests.yml`, never references `autopilot.yml`/Autopilot cancellation, and retains the current-main replacement-run guard. The independent manual boolean + repository-variable gate assertions remain unchanged.
- CI evidence before correction: Python 3.12 had 1,156 tests with exactly this one stale assertion failing; all other unit tests passed, and both architecture oracles plus read-only security audit and GitGuardian passed. Python 3.10/3.13 were still running. The corrected PR head must receive a fresh full matrix before merge.


## Follow-up checkpoint — task-ID path validation and Autopilot provider preflight

- PR #279's security finding is valid: task IDs are interpolated into the worktree directory `workdir/wt/<task-id>`, change-note path `docs/changes/<task-id>.md`, log names, and generated prompts. Before this fix, `validate_task_graph` checked only for a non-empty ID; a malicious registry ID such as `../escape` or an absolute path could escape the intended worktree root.
- The task-ID guard accepts one ASCII path component only: alphanumeric first and last, with alphanumeric/period/underscore/hyphen internally, maximum 64 characters. It rejects POSIX/Windows separators, absolute paths, NUL, whitespace, trailing dots, Windows device names (CON/PRN/AUX/NUL/COM1-9/LPT1-9), and oversized IDs. Tests cover invalid POSIX/Windows forms and valid IDs/dependency links. The current 125 task IDs were checked for uniqueness and grammar compatibility.
- PR #279 was originally based on `65dc4fbfaabd613ca120f4b1ff7f4fe43ab553b1`; its branch has been merged with current main `6ded4a85899e29f68a04a84bd5ca96b4afe5e4a4` to resolve the overlap with PR #280 while retaining the task-ID patch.
- Autopilot workflow run `52108611487` (manual `workflow_dispatch`, on the pre-#280 main SHA) completed with failure at provider preflight, not cancellation. Its log says only 1 usable model was found where the configured quorum requires 3 usable models for an author and 2 independent reviewers; several provider probes returned upstream server errors. No roadmap task was started by that run. Do not weaken the independent-review quorum merely to mask provider outages.
- PR #280 now removes janitor cancellation of Autopilot runs and extends the default work window to 300 minutes. No Autopilot run was active when inspected after that merge. The GitHub connection available in this session does not expose a workflow-dispatch or repository-variable write action, so no new external-provider run is claimed.
- Main CI for #280's merge is running separately; its current run IDs are recorded in the live Actions state. Repository coverage remains partial.

## Follow-up checkpoint — Autopilot provider preflight and diagnostics

- Rerun attempt 2 of workflow run `52108611487` (job `161134046428`) also failed at provider preflight; no roadmap task was started or merged. It enumerated 18 model candidates: 17 failed the filesystem-edit probe and only `groq/qwen/qwen3.8-27b` passed. The failures comprised nine build-only responses, seven upstream server errors, and one model that claimed to create the probe file but did not. The NVIDIA response also exposed a missing provider function/account error. The independent-review quorum remains three models (one author plus two reviewers); it was not weakened.
- PR #281 merged as `58d2bad64a263d785912344beba1463606cf5a62`. It enables OpenCode error logs, extracts provider error messages in `tail()`, restores the model-probe timeout to 300 seconds, and adds a regression test. Its PR matrix passed 1,158 tests on Python 3.10, 3.12, and 3.13, both f64 Oracle architectures, read-only security audit, and GitGuardian.
- The first provider-preflight failure did not preserve enough diagnostics; the second run's captured output confirms multiple provider/server/tool failures, not a proven single quota cause. The documentation now distinguishes the separate 429 reproduction from the original run's unproven cause.
- The connected GitHub tools expose workflow reruns but not a new `workflow_dispatch` action. Rerunning the old job uses its original commit and cannot validate PR #281's new logging code. A fresh manual dispatch from current `main` is required to exercise the new diagnostics and resume roadmap execution. Do not start a competing run or weaken the review quorum.
- At this checkpoint, no pull requests remain open. Repository coverage remains partial; continue the next inspection only after the fresh Autopilot dispatch is available.

## Follow-up checkpoint — strict graph-name selection

- Repository head inspected before this repair: `4b0fa52cf75992c96cd32a97b851faf44a128de5`; the PR #281 post-merge CI run `52113321213` completed successfully, including Python 3.10/3.12/3.13, x64/ARM64 f64 oracles, and Pages deployment.
- Current review batch covered graph selection in `src/nova/core.py`, `src/nova/pybackend.py`, `src/nova/wasm.py`, and the receipt selector in `src/nova/receipt.py`, plus `tests/test_default_graph.py`.
- Confirmed defect: the three execution/compiler paths used `graph_name or default_graph_name(...)`, so an explicitly supplied empty string silently selected the default graph. `receipt._resolve_graph` correctly defaults only for `None`, exposing an API inconsistency and allowing a malformed caller selection to execute a different graph.
- Repair on branch `fix/strict-graph-selection`: default selection now occurs only when `graph_name is None` in interpreter, compiled-Python, and WASM compilation. A regression test covers all three paths, receipt creation, and both compiler entry points.
- Validation is pending PR CI; no merge or test success is claimed until GitHub reports it.
- Repository inventory remains 493 tree entries. The source/test inventory is complete at the path level, but content-level review and caller/test tracing remain partial; no full-repository or production-security sign-off is claimed.
### PR #282 validation result

- PR CI run `52114836314` completed successfully on head `d3b93ee089dcd48e3a4de0469257f05292ff44b1`.
- Python 3.10, 3.12, and 3.13 each passed all 1,159 unit tests (5 optional skips); the new empty-graph-name regression passed on all three versions.
- Both x64 and ARM64 f64 oracle jobs passed. The read-only PR security audit and GitGuardian checks passed. The write-capable security/quality audit and Pages deploy were skipped on the pull-request event by workflow design.
- The fix is ready to merge; the full repository content review remains partial.
## Follow-up checkpoint — PR #282 merged; provider quorum remains blocked

- PR #282 (`fix: reject explicitly empty graph names consistently`) was squash-merged to `main` as `31a23b3dfd8febdba94733ab2e77e8c5f2a815a6` after the latest-head CI run `52115969916` passed. Python 3.10/3.12/3.13 each passed 1,159 tests (5 optional skips); the new empty-name regression passed on all three. x64/ARM64 f64 oracle jobs, read-only PR security audit, and GitGuardian passed. PR-event write-capable security audit and deploy were skipped by workflow design.
- The repaired entry points now default only when `graph_name is None`: interpreter (`core.execute_module`), compiled Python (`pybackend.compile_graph`), and WASM (`wasm.compile_graph`). Explicit `""` is rejected consistently, matching receipt creation.
- The fresh Autopilot dispatch `52113914486` completed with failure at provider preflight, not due to cancellation or code-test failure. It found only one usable model for the required three-model quorum; candidate failures included upstream provider errors, a missing NVIDIA function/account binding, and OpenCode free-usage limits. Do not lower the independent-review quorum. No roadmap task was started.
- The stale merged branches `fix/autopilot-visible-provider-errors` and `rebase/autopilot-task-id-path-guard` had zero commits unique to themselves and were fast-forwarded to the new `main` head using expected-SHA leases. No open PRs remain. Branch deletion is not exposed by the connected GitHub actions; the refs are now identical to `main`, not divergent work.
- Post-merge main CI run `52117119382` is running on `31a23b3dfd8febdba94733ab2e77e8c5f2a815a6`; verify its Python matrix, architecture oracles, and deployment separately.
- The 493-entry repository inventory remains a path-level inventory. This round reviewed graph-selection paths and the archive replay boundary; content-level inspection across the full repository remains partial. No complete-understanding or production-security sign-off is claimed.
## Follow-up checkpoint — post-#282 main validation and next inspection batch

- Main CI run `52117119382` completed successfully on code commit `31a23b3dfd8febdba94733ab2e77e8c5f2a815a6`: Python 3.10/3.12/3.13 each passed 1,159 tests (5 optional skips); both x64 and ARM64 f64 oracle jobs passed; GitHub Pages deployment succeeded.
- The main-branch commits after `31a23b3` (`4d3cf1a`, `8b78dd0`, and `fca97e8`) are documentation-only checkpoints; the code validated by run `52117119382` is unchanged.
- Additional inspection batch covered `src/nova/regions.py`, `src/nova/loops.py`, `src/nova/numeric.py`, `src/nova/json_limits.py`, `src/nova/text.py`, `src/nova/core.py`, and their focused region/loop/matrix tests. No additional confirmed defect was established in this batch; the 16-level conditional-region cap, 64-graph module limit, and visited-set traversal bound the reviewed nested-region paths.
- Current repository tree inventory: 494 entries, not truncated; 22 Python source files under `src/nova/` and 107 test files. This is a complete path inventory, not complete line-by-line content inspection.
- No open pull requests remain. The two historical merged branch refs are aligned to the current `main` SHA; their only remaining issue is that the connector does not expose branch deletion.
- Autopilot run `52113914486` remains a provider-preflight failure with one usable model against the required three-model quorum. No task execution is claimed; the provider/credential availability issue remains external and the quorum stays unchanged.