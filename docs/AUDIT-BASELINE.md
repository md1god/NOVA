# NOVA Baseline Audit — Stage 0

**Audit date:** 2026-12-23 (follow-up evidence appended after the initial baseline)
**Audited repository:** `md1god/NOVA`  
**Initial audited baseline commit:** `96500e98c056945db83fc1c5e319fa994744d2b4`  
**Audit type:** repository/documentation/source inspection plus GitHub Actions status inspection  
**Important:** this is not a security audit, formal verification, local performance benchmark, or exhaustive code review.

## 1. Executive assessment

NOVA is an experimental, research-oriented typed graph execution prototype with a small textual authoring language and scientific/reproducibility features. It is not yet a general-purpose programming language, native compiler, production runtime, operating-system language, or universal machine ISA.

The existing implementation is substantial enough to preserve and evolve. The recommended strategy is incremental: freeze and test the current semantic subset, resolve documentation drift, define a versioned Core contract, then add structured control flow and language features before committing to a native backend.

## 2. Evidence inspected

Files inspected on the default branch:

- `README.md`
- `FINDINGS.md`
- `docs/support-matrix.md`
- `docs/architecture.md`
- `spec/NOVA-IR-v0.1.md`
- `docs/design-influences.md`
- `docs/THREAT_MODEL.md`
- `pyproject.toml`
- `.github/workflows/tests.yml`
- `src/nova/core.py`
- `src/nova/pybackend.py`
- `src/nova/cli.py`
- `src/nova/receipt.py`
- `src/nova/conformance.py`
- `web/nova-verify.mjs`
- selected tests: `test_budget.py`, `test_verifier_agreement.py`, `test_conformance_agreement.py`

This was followed by a complete recursive Git tree inventory: 269 tracked paths, including 9 Python modules, 27 Python test modules, 82 valid and 77 invalid conformance fixtures, 25 example paths, 11 documentation files, and one GitHub Actions workflow. The tree inventory is complete; content review remains focused rather than a line-by-line audit of every file. Missing guessed paths were not treated as proof that a feature does not exist; feature status is based on inspected implementation and the repository's own evidence ledger/support matrix.

## 3. Confirmed implementation baseline

| Area | Evidence-based status |
|---|---|
| Typed Core Graph | Implemented as a versioned graph format with typed operations and validation |
| Validator | Implemented; closed schemas reject unknown fields |
| Reference interpreter | Implemented for the registered v0.1 operation subset |
| NOVA Text | Implemented as a limited authoring syntax; not a complete general-purpose language |
| Python backend | Experimental source-lowering/conformance backend; not native code generation |
| CLI | Implemented for validation/execution, inputs, tracing, backend selection, and interpreter budgets |
| Capabilities/effects | Narrow experimental capability model; not a general OS sandbox |
| Contracts | Runtime `require`/`ensure` checks; not universal or mathematical proofs |
| Receipts | SHA-256 content-bound reproducibility records; no author identity/signature |
| Browser verifier | Independent JavaScript implementation for a limited subset; unsupported features are not verified |
| Scientific track | Statistical/discovery operations, bounded resampling, and discovery/holdout workflow exist |
| Standard library/package manager | Not established by inspected evidence |
| Native compiler | Not established by inspected evidence |
| General-purpose memory/ownership model | Not established by inspected evidence |
| Production sandbox | Explicitly absent |
| Full IDE/SDK | Not established by inspected evidence |
| Full web/mobile/desktop/game targets | Not established by inspected evidence |
| Self-hosting compiler / OS / custom processor | Future research targets, not current capabilities |
| Universal AI-agent protocol | Not implemented; roadmap target |

## 4. CI evidence at audit time

GitHub Actions run `51120306119` was triggered by the roadmap README commit. On the first inspection, Python 3.12 and 3.13 had passed while 3.10 was running. A later inspection confirmed **all three matrix jobs (3.10, 3.12, 3.13) completed successfully**, including unit tests, interpreter and Python-backend conformance, examples, receipt round trips, and the browser verifier.

A new documentation-only run `51121392501` for the latest audit-documentation commit was queued when checked; its result is not yet known. Do not claim that latest run passed until it completes.

Baseline run: https://github.com/md1god/NOVA/actions/runs/51120306119  
Latest docs run: https://github.com/md1god/NOVA/actions/runs/51121392501

## 5. Confirmed limitations and inconsistencies

### 5.1 Execution budgets are partial

`core.py` implements optional interpreter-only `Budget(max_steps, max_work)`. The step counter bounds executed nodes. Work is an estimate that counts nodes, array elements, and selected resampling work. It is not a wall-clock, CPU-time, or memory limit.

The CLI exposes `--max-steps` and `--max-work` only for the reference interpreter. The Python backend and browser verifier do not enforce these budgets. The `Limits` validator bounds selected input/graph dimensions but is not a runtime sandbox.

### 5.2 Documentation drift

The threat model's execution-budget scope has now been corrected: interpreter-only `max_steps`/`max_work` are documented, with the absent wall-clock, CPU-time, memory budgets and OS sandbox stated explicitly. The browser verifier's scalar-`f64` support and its basic `f64[]` `len`/`get`/`sum`/`mean`/`min`/`max` subset are documented; remaining array operations and statistics are still excluded. See follow-up commits `a5da51f` (threat model), `c2d6c47` (README), `32b31d1` (roadmap), and `b413ee3` (README).

### 5.3 Core control flow is incomplete

The architecture and v0.1 specification describe an initial straight-line DAG/dataflow subset. General structured branches, loops, functions, modules, generics, and a full language execution model remain future work.

### 5.4 Backend portability is limited

The Python backend is a conformance/lowering experiment and shares the Python runtime and validator with the reference implementation. It is not an independent native backend. The browser verifier is more independent but supports a narrower operation/type subset. The support matrix must remain explicit and fail closed.

### 5.5 Receipts are not proofs of truth

Receipts establish that a recorded computation reproduces under the declared implementation semantics. They do not establish authorship, hypothesis validity, novelty, real-world truth, universal contract correctness, or safety of arbitrary execution.

### 5.6 Security and supply chain

The inspected materials explicitly state that NOVA is not audited and that the interpreter is not a sandbox. There is no basis to claim production isolation, memory safety, signed provenance, or a secure package supply chain.

### 5.7 Type-registry and language-surface gaps

The implementation declares `i64`, `u32`, `u64`, and `f32` among constant types, but the current input/value type sets and operation signatures are narrower: the registered executable operation subset uses `bool`, `i32`, `f64`, and `f64[]`. These extra constant types do not have a corresponding general operator/input ecosystem. In addition, numeric normalization explicitly converts `f64` and `f64[]` but passes other constant values through, so `f32` does not currently have a demonstrated binary32 rounding contract.

NOVA Text is a line-oriented v0.1 authoring subset. It supports graph inputs, constants, registered operations, outputs, contracts, capability declarations, and bounded compile-time `repeat` expansion. The repeat construct unrolls to a finite graph; it is not a runtime loop. General functions, strings, runtime branches, data-dependent loops, and a complete module/type system are not established.

**Action:** before freezing Core v1, decide whether unsupported scalar types are rejected, explicitly marked constant-only, or fully implemented with cross-backend semantics and tests. The detailed [type and operation coverage matrix](TYPE-OPERATION-MATRIX.md) now records the current boundary. Do not describe a declared type as generally supported merely because a constant node accepts it.

## 6. Architecture recommendation

Preserve the current Python implementation as a reference model while designing a versioned, language-neutral semantic Core. Do not make Python syntax, Python object semantics, or Python execution the normative NOVA language definition.

Before native compiler selection, specify and test:
- source locations and module identity;
- stable operation identifiers and semantic versions;
- control-flow regions and block arguments;
- value and effect dependencies;
- explicit type conversion and numeric semantics;
- memory, ownership, aliasing, and resource lifetimes;
- error propagation and cancellation;
- determinism classes and floating-point guarantees;
- capability and effect semantics;
- serialization/canonicalization and compatibility rules;
- backend conformance and unsupported behavior.

Prototype candidate compiler infrastructures only after representative NOVA programs and semantic requirements exist. Compare LLVM, MLIR, and Cranelift against the same benchmark and conformance suite; do not select by popularity alone.

## 7. Immediate Stage 0 actions

- [x] Inspect current project overview, specification, architecture, support matrix, findings, source, tests, and CI configuration.
- [x] Inspect latest relevant CI run and record its partial status accurately.
- [x] Correct the threat-model budget description and align its browser-verifier scope with the implemented scalar-`f64` subset.
- [x] Confirm the decision register exists and explicitly distinguishes ACCEPTED, PROVISIONAL, DEFERRED, REJECTED, and SUPERSEDED decisions.
- [x] Confirm the language/compiler research matrix exists and separates language design from compiler infrastructure.
- [x] Link audit, threat model, decision register, and research matrix from README; correct Stage 0 references in the universal roadmap.
- [x] Complete the recursive Git tree inventory (269 tracked paths) and test/conformance fixture inventory. This closes inventory only, not full content review.
- [ ] Re-run/inspect CI after the latest documentation changes; the run for README commit `b413ee3` was still in progress when this follow-up was written.

## 8. Exit criteria for Stage 0

Stage 0 is complete only when the repository has:
1. an evidence-backed baseline and explicit unsupported list;
2. consistent README, roadmap, support matrix, threat model, and findings (the threat-model/README/roadmap corrections above are complete; a full cross-document review remains);
3. a decision register separating accepted decisions from hypotheses;
4. a comparative language/compiler research matrix;
5. a reproducible CI baseline with all matrix jobs complete;
6. a reviewed, versioned plan for the Core v1 design.

No compiler rewrite or broad language expansion should begin before these criteria are met.


## 9. Git tree inventory — refreshed 2026-12-23

The initial Stage 0 inventory recorded 269 tracked files. A fresh recursive Git tree read of current `main` at `5143c9b` returned **342 entries: 321 blobs (files) and 21 tree entries (directories)**; GitHub reported `truncated: false`.

Current file counts by top-level area:

| Area | Files |
|---|---:|
| Root files | 5 |
| GitHub configuration (`.github`) | 8 |
| Benchmarks | 8 |
| Conformance corpus | 175 |
| Documentation | 15 |
| Examples | 29 |
| Sketches | 1 |
| Specification | 1 |
| Python source package | 14 |
| Tests (including JavaScript tests) | 53 |
| Tools | 7 |
| Web verifier/demo | 5 |
| **Total files** | **321** |

The Python source package contains 14 modules. The `tests/` directory contains 46 top-level `test_*.py` modules (plus JavaScript tests and support files). The conformance corpus contains 92 valid and 83 invalid fixture files. The repository has seven workflows under `.github/workflows/`.

This refresh closes current tree enumeration only. It does not mean all 321 files have been read line by line, nor does it complete semantic review, security audit, or the v0.1 compatibility freeze.

## 10. Follow-up verification — 2026-12-22

The following changes were made after the initial audit. They are documentation corrections; no runtime implementation was changed in this follow-up.

| Commit | File(s) | Change |
|---|---|---|
| `a5da51f` | `docs/THREAT_MODEL.md` | Corrected interpreter-only budget scope and scalar-`f64` browser verifier coverage. |
| `c2d6c47` | `README.md` | Linked the threat model and stated its actual limits in English and Arabic. |
| `32b31d1` | `docs/ROADMAP-UNIVERSAL.ar.md` | Corrected Stage 0 status: Git tree inventory is complete, content review remains partial, and prior CI evidence is distinguished from a newer run. |
| `b413ee3` | `README.md` | Synchronized Stage 0 status and changelog in English and Arabic. |

Source inspection confirmed that `web/nova-verify.mjs` accepts scalar `f64` and implements the registered scalar operations. `tests/test_browser_f64.py` exercises seeded random and edge-value receipts and checks that a changed result fails verification. It does not establish support for `f64[]`, statistical operations, or universal cross-platform IEEE-754 equivalence.

CI run `51128483634` completed successfully on commit `97ec708` across Python 3.10, 3.12, and 3.13. The later documentation runs were still in progress when this follow-up was recorded; see the current Actions page before claiming the latest commit passed:
https://github.com/md1god/NOVA/actions

This follow-up does not close Stage 0. The full content review, complete document consistency pass, final compatibility baseline, contribution/RFC policies, and generated feature manifest remain open.


## 11. Follow-up verification — coverage-matrix correction

A cross-document review found one concrete inconsistency: `docs/TYPE-OPERATION-MATRIX.md` described browser verification as unsupported for all `f64`, while `docs/support-matrix.md`, `docs/FEATURE-STATUS.json`, `README.md`, the browser verifier, and its differential tests establish support for a limited scalar-`f64` subset. The matrix was corrected to distinguish scalar `f64` from `f64[]` and statistical operations, which remain unsupported in the browser.

| Commit | File(s) | Change |
|---|---|---|
| `cf5fa33` | `docs/TYPE-OPERATION-MATRIX.md` | Corrected the browser scalar-`f64` coverage statement and operation-family summary. |
| `b9c66f0` | `README.md` | Added English and Arabic cross-links clarifying scalar-`f64` support versus unsupported arrays/statistics. |

CI run `51129960518` completed successfully on `42dfa94` across Python 3.10, 3.12, and 3.13. The run triggered by the latest README commit, `51135404470` on `b9c66f0`, was still in progress at the time of this update; no conclusion is claimed for it. This is a documentation consistency correction, not a runtime change.



## 12. Source-review finding — long inline JSON path probing

A targeted review of `load_module` found that a single-line JSON string was first passed to `Path.exists()` as a possible filename. On platforms that raise `OSError: [Errno 36] File name too long`, valid inline JSON longer than the filesystem filename limit failed before JSON parsing. This was reproduced with Python's `pathlib.Path.exists()` using a long single-line string.

The regression test `test_load_module_accepts_long_single_line_json` now serializes a valid sample module to compact one-line JSON and asserts it can be loaded. The loader now catches path-probing `OSError` and falls back to parsing the original string as JSON.

| Commit | File(s) | Change |
|---|---|---|
| `c87ce01` | `tests/test_core.py` | Added regression coverage for valid long single-line JSON. |
| `3ca776d` | `README.md` | Documented the regression test. |
| `7d169ff` | `src/nova/core.py` | Made failed path probing fall back to JSON parsing. |
| `5bd9adb` | `README.md` | Documented the loader fix in English and Arabic. |

The test workflow for the latest README commit `5bd9adb` was queued/in progress when this note was written. The fix is not marked CI-verified until all Python 3.10, 3.12, and 3.13 jobs complete successfully.

## 13. Numeric portability review — independent oracles and finite multi-architecture evidence

The initial review found a verification gap: the original tests did not establish that scalar `f64.sqrt` and arithmetic results matched bit-for-bit across independent runtimes or architectures. That initial finding has since been addressed for the finite input corpus described below. The remaining limitation is not an absence of an oracle; it is that finite test vectors cannot prove correct rounding for every possible binary64 input or every platform.

The Python reference interpreter and generated Python backend share the same scalar `numeric.evaluate` implementation, so agreement between those two entry paths is not independent algorithmic evidence. The JavaScript verifier is compared against independent high-precision/rational oracle vectors. Composite `f64[]` and statistical operations are not yet covered by equivalent independent oracles.

The normative portability claim should remain scoped to the tested evidence and documented runtime assumptions. Finite differential coverage must not be described as a universal proof.

### Evidence update — 2026-12-23

The independent oracle gap has been addressed in code and exercised across architectures:

- `tests/test_sqrt_oracle.py` now uses an 800-digit `Decimal.sqrt` oracle over 12 distinct curated inputs (including signed zero and subnormal boundaries) plus 128 deterministic positive finite binary64 samples.
- The interpreter and generated Python backend both route `core.f64.sqrt` through the shared `numeric.evaluate` function. The two entry paths are exercised, but they are not independent Python numerical implementations.
- `tests/generate_sqrt_oracle_vectors.py` produces 140 exact input/output bit-pattern vectors; `tests/js/test_sqrt_oracle.mjs` checks JavaScript `Math.sqrt` against them.
- `tests/test_f64_oracle.py` adds an exact-rational oracle for scalar `add`, `sub`, `mul`, `div`, all six comparisons, `neg`, and `abs` over 41 curated pairs (signed zero, subnormals, normal/min/max boundaries, `2**53`, cancellation, overflow boundaries, zero divisors) plus 128 seeded pairs: 169 unique input pairs and 244 unique unary inputs. Both the interpreter and generated Python backend entry paths are checked; error-required cases must raise `NovaError`. The Python paths share scalar evaluation code, so this is entry-path coverage rather than two independent Python implementations.
- `tests/generate_f64_oracle_vectors.py` emits those 169 pairs as a fixture; `tests/js/test_f64_oracle.mjs` performs 2,028 JavaScript checks (four arithmetic operations, six comparisons, `neg`, and `abs` per pair), requiring bit-identical results or a non-finite JavaScript result where NOVA requires an overflow/zero-divisor error.
- `tests.yml` targets Ubuntu x64 and Ubuntu ARM64, verifies each runner's actual `platform.machine()`, and makes Pages deployment depend on both the ordinary test matrix and the f64 portability matrix (both the Decimal `sqrt` oracle and exact-rational scalar oracle). The macOS ARM64 oracle runs the same checks in a separate scheduled/manual workflow (`.github/workflows/sqrt-macos.yml`) because hosted macOS jobs can be cancelled while queued for about 15 minutes with zero steps (job `158817003979` in run [51400073001](https://github.com/md1god/NOVA/actions/runs/51400073001)).
- Runs [51392086375](https://github.com/md1god/NOVA/actions/runs/51392086375) (commit `a69cfc8`) and [51407945252](https://github.com/md1god/NOVA/actions/runs/51407945252) (merged commit `872aa8a`) passed the Python test matrix, all three oracle jobs including macOS ARM64, and Pages deploy. The latest per-commit run [51431264169](https://github.com/md1god/NOVA/actions/runs/51431264169) on `5143c9b` passed all six jobs: 397 unit tests on each of Python 3.10/3.12/3.13; interpreter and Python conformance 129/129; WASM conformance 93/129 with 36 explicitly unsupported cases skipped and zero failures; both Ubuntu x64/ARM64 oracle jobs; and GitHub Pages deployment. The separate security/quality audit [51431264924](https://github.com/md1god/NOVA/actions/runs/51431264924) also passed. Run [51388427988](https://github.com/md1god/NOVA/actions/runs/51388427988) was superseded before completion.

The remaining claim is deliberately narrow: these vectors provide strong differential evidence for the tested inputs, not an exhaustive proof of correctly-rounded behavior for every binary64 input or every conforming platform.

## 14. Validator ancestor-memory complexity — corrected

A source review found that effect-order validation constructed and retained a transitive-ancestor bitset for every node, although those sets were used only to check ordering between operations with matching effect kinds. On a long dependency chain this retained `V(V-1)/2` ancestor bits, a quadratic memory pattern. With the configured 100,000-node graph limit, the bit payload could approach 625 MB before Python object overhead.

The implementation was changed to propagate only the latest ancestor position per distinct effect kind. The ordering condition is unchanged: the immediately previous operation of a given effect kind must be an ancestor of the current operation. Complexity for this analysis is now `O(VK + EK)` time and `O(VK)` auxiliary storage, where `K` is the number of effect kinds.

A 25,000-node ordered effect-chain regression test was added. Existing tests retain coverage for unordered-effect rejection and ordered-effect acceptance. The correction and 25,000-node regression test passed the full Python 3.10/3.12/3.13 CI matrix on commit `b5eb99b` ([run 51277999165](https://github.com/md1god/NOVA/actions/runs/51277999165)).

## 15. Empty correlation scan allocation — corrected

A source review found that `_scan_columns` accepted an empty target with an empty matrix for any positive column count because the shape check `0 == 0 * columns` always succeeds. It then attempted to construct one empty list per requested column. A caller could supply the maximum positive `i32` column count and trigger an impractically large allocation before the downstream correlation routine rejected the empty sample.

The implementation now rejects targets with fewer than three rows before shape multiplication and column allocation. This matches the minimum sample size required by the correlation operation. Regression tests cover both `scan_corr_r` and `scan_corr_p` with empty inputs and `2**31 - 1` columns.

The correction and hostile-input regression tests passed the complete Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 16. Loop work-budget undercount — corrected, CI verified

A loop body could previously contain `f64[]` constants and statistical operations. The outer interpreter's loop charge counted body nodes only, while nested body execution received no shared `Budget`; therefore array-element and resampling work could exceed the caller's `max_work` without being charged.

The loop validator now restricts every body node result to scalar `bool`, `i32`, `i64`, or `f64`. This excludes arrays and the variable-cost statistical operations that consume them. The regression test adds an array-valued node to an otherwise valid loop body and checks rejection by both Python executors. The implementation boundary is now reflected in the draft spec, threat model, support matrix, and feature manifest.

The implementation and regression test passed the complete Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 17. Empty nested repeat expansion work — corrected, CI verified

The NOVA Text expander previously limited the number of emitted lines and the size/depth of individual repeat ranges, but it did not cap the total number of iterations across nested repeat blocks. Empty nested blocks emit no lines, so they could perform combinatorial work without approaching the emitted-line limit.

The expander now increments a shared work counter for every repeat-block visit, every actual iteration, and every source line scanned while finding a block boundary, rejecting expansion after 1,000,000 total work units. Counting visits and boundary scans prevents zero-range blocks and large empty bodies from being revisited or rescanned combinatorially inside an outer loop without consuming the budget. The 250,000 emitted-line cap and nesting-depth cap remain independent. Regression tests cover nested empty ranges, zero-range blocks repeatedly visited from an outer loop, and repeated scanning of a large empty body.

The implementation and regression tests passed the full Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 18. Unhashable graph names — corrected, CI verified

`validate_module` previously constructed the loop-body graph lookup before validating graph names. A graph whose `name` was a list or dictionary caused Python to raise `TypeError` while hashing the key, bypassing the normal `NovaError` validation path.

The lookup now includes only graphs whose names are strings. The list-valued graph-name regression passed as part of the full Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 19. Repeat regression fixture newline escaping — corrected, CI verified

A source-level review found that three newly added NOVA Text repeat-budget regression tests used double-escaped newline sequences (`\\n`) in their Python string literals. Those fixtures therefore did not construct the intended multiline source programs. The literals were corrected to ordinary newline escapes (`\n`) so the tests exercise nested empty repeats, repeated zero-range blocks, and repeated boundary scanning as designed.

The corrected fixtures contain ordinary Python `\\n` escapes. The repeat-expansion regression tests passed on Python 3.10, 3.12, and 3.13 in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 20. Browser i64 comparison/cast fixture newline escaping — corrected, CI verified

The browser i64 comparison and explicit-cast conformance test also contained double-escaped newline sequences in its NOVA Text source strings. This would prevent those cases from constructing the intended multiline programs. The test literals were corrected to ordinary `\n` escapes. A repository-wide scan of all Python files under `tests/` found no other double-escaped `\\n` source fixtures after correcting the repeat tests and this i64 test.

The corrected browser i64 comparison/cast fixtures passed the full Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 21. Graph-count limit preflight — corrected, CI verified

`validate_module` previously constructed the graph-name lookup before enforcing `Limits.max_graphs`. This performed avoidable work on modules that were already over the configured graph-count limit. The limit check now precedes graph-name indexing. A regression test supplies graph dictionaries whose `.get()` method raises, and verifies that an over-limit module is rejected with the configured `NovaError` before any graph-name lookup occurs.

The source and regression test passed the full Python 3.10/3.12/3.13 workflow in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358).

## 22. GitHub Actions failure burst and trigger correction — latest CI verified

A review of the repository's recent Actions history found eight failed `NOVA tests` workflow runs during rapid one-file-at-a-time pushes. The failures were not all independent defects:

- Two earlier runs (`51279042187`, `51279034420`) failed the new loop-body array rejection regression before the implementation commit `e77500cb` added the scalar-only body validation. The current `src/nova/loops.py` contains that guard, and `tests/test_loops.py` retains the regression.
- Six later runs (`51279550688`, `51279558221`, `51279588112`, `51279595064`, `51279638986`, `51279643914`) failed NOVA Text repeat tests. The initial nested-repeat fixture used double-escaped newlines, so it was parsed as one invalid line; another assertion expected the old expanded-line diagnostic instead of the parser's current repeat-work-limit diagnostic. The fixtures are now real multiline source strings, and the expansion-bomb assertion now matches `repeat expansion exceeds`.

The workflow previously ran on every push, including README and documentation-only commits, and had no concurrency policy. `.github/workflows/tests.yml` now ignores Markdown/documentation-only changes and cancels superseded runs within the same branch/PR concurrency group. Code, tests, examples, and workflow changes still trigger the three-version Python matrix.

The latest source/workflow commit `5143c9b` completed [CI run 51431264169](https://github.com/md1god/NOVA/actions/runs/51431264169) successfully: 397 unit tests passed on each of Python 3.10, 3.12, and 3.13; interpreter and Python conformance passed 129/129; WASM passed 93/129 supported cases with 36 unsupported cases skipped and zero failures; both Ubuntu x64/ARM64 numeric oracle jobs passed; and GitHub Pages deployed. The separate security/quality audit [51431264924](https://github.com/md1god/NOVA/actions/runs/51431264924) passed. Historical failed/cancelled runs remain in Actions history; they are not evidence that the current source/workflow baseline fails.

## 23. Deterministic seeded fuzzing and minimized regressions

`tests/test_fuzz_deterministic.py` converts the earlier ad-hoc hostile-input checks into five fixed-seed, fixed-count mutation suites: NOVA Text parsing (350), JSON module loading (250), structural validation (220), receipt verification (180), and observation archive reading (250). `tests/test_browser_verifier.py` adds 250 seeded receipt mutations for the JavaScript verifier (1,500 total). Every mutation must return a valid result or raise `NovaError`; receipt verification returns a problem list. Minimized regression cases from the earlier audits remain in `tests/test_core.py`, `tests/test_loops.py`, `tests/test_limits.py`, `tests/test_text.py`, `tests/test_obs.py`, `tests/test_receipt.py`, and `tests/test_browser_verifier.py`. Local runs passed (5 fuzz tests in 0.216s; 9 browser-verifier tests in 4.718s) without finding a new host-language exception or acceptance disagreement. Seeded runs are finite evidence, not exhaustive proof.

## 24. Superseded Dependabot action hygiene

Added `tools/prune_superseded_dependabot.py` and `.github/workflows/prune-superseded-dependabot.yml`, scheduled weekly and manually dispatchable only (never on pushes or pull requests). It closes open superseded Dependabot action PRs and deletes obsolete `dependabot/github_actions/...` branches only when the PR head belongs to this repository, the author is `dependabot[bot]`, the PR is not merged, and every action version added by the patch is already matched or exceeded by the highest pinned action version on the default branch. Action version parsing supports tags, SHA pins with `# vX.Y.Z` comments, and nested action paths. Unit tests (`tests/test_dependabot_hygiene.py`, 8 tests) cover parsing, supersession rules, candidate filtering, dry-run/apply behavior with a fake client, and scheduled/manual-only workflow triggers. A read-only dry run against the live repository reported four closed stale branches as safe to delete: PRs #64 (`actions/checkout-7`), #65 (`actions/github-script-9`), #66 (`actions/setup-node-7`), and #67 (`actions/setup-python-7`). Actual cleanup was verified after the workflow was dispatched. Manual dispatch of `.github/workflows/prune-superseded-dependabot.yml` on `main` ([run 51415038991](https://github.com/md1god/NOVA/actions/runs/51415038991)) completed successfully. GitHub API checks after the run showed PRs #64–#67 still closed and unmerged, and the repository branch list contained only `main`, confirming the four obsolete branches were deleted.

## 25. Benchmarks at documented validation and execution limits

Added `benchmarks/limits_bench.py`, `benchmarks/LIMITS.md`, `benchmarks/results-limits-2026-12-23.json`, and `tests/test_limits_bench.py`. Six default workloads match `nova.DEFAULT_LIMITS` sizes: NOVA Text parsing (100,000 nodes), validation of 250,000 total nodes, rejection of a 100,001-node graph, rejection of 250,001 total nodes, reference-interpreter execution of a 100,000-node graph under matching `Budget(100000,100000,100000)`, and `core.f64a.sum` over 1,000,000 `f64` elements. Each workload's result is asserted before timing; timing is wall clock with warm-up and repeated samples, and memory is `tracemalloc` peak Python allocation for one separate call.

Recorded run (CPython 3.13.7, Windows 10 x64, 4 logical CPUs, 5 samples after 1 warm-up): parsing 443.310 ms / 95,677,228 bytes; validating 250,000 nodes 2394.871 ms / 75,577,353 bytes; rejecting 100,001 per-graph nodes 0.014 ms / 2,402 bytes; rejecting 250,001 total nodes 1925.240 ms / 75,577,353 bytes; interpreting 100,000 nodes 1286.222 ms / 62,544,140 bytes; summing 1,000,000 `f64` elements 936.350 ms / 8,655,611 bytes. The per-graph limit is rejected before node validation, whereas the total limit is checked incrementally after each graph, so an over-total module still pays to validate earlier graphs; this is an optimization target, not a semantic guarantee. The array fixture shares one Python float object (`[1.25] * length`), so its traced peak is a lower bound for distinct values. The local smoke test passed (1 test, 0.502s). These are finite sampled measurements on one shared machine, not an RSS measurement, native-code comparison, wall-clock guarantee, or sandbox claim. CI verification is recorded in FINDINGS.md.


## 26. Checkout credential persistence warnings — corrected

The repository security/quality audit [run 51430490940](https://github.com/md1god/NOVA/actions/runs/51430490940) completed successfully, but `zizmor` reported five medium-severity `artipacked` warnings at the five `actions/checkout` steps in `tests.yml` (three), `sqrt-macos.yml` (one), and `prune-superseded-dependabot.yml` (one). These were not confirmed credential exposures; they reflected the default behavior of persisting the checkout token in the local Git configuration after checkout. None of these workflows needs authenticated Git operations after checkout. All five steps now explicitly set `persist-credentials: false`. The Dependabot cleanup script still receives its workflow token explicitly as `GITHUB_TOKEN` for GitHub API requests; it does not rely on Git credential persistence. The updated workflow YAML validation, `zizmor` security audit, dependency/secret/configuration scan, and detected quality checks all passed in [run 51431264924](https://github.com/md1god/NOVA/actions/runs/51431264924). The full Python matrix, both numeric oracle jobs, and Pages deployment passed in [run 51431264169](https://github.com/md1god/NOVA/actions/runs/51431264169). The previous five `artipacked` warnings no longer appear in the new `zizmor` log.
