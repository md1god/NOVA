# Stage 0 content audit — inventory and coverage ledger

**Snapshot:** 2026-12-25  
**Audited revision:** `733d940fd7a5a10b87a61af9c09e6328c57ef67d` (main)  
**Audit type:** repository-tree inventory plus targeted source/specification review.  
**Status:** Partial audit; Stage 0 is not complete.

## 1. Reproducible repository inventory

The recursive Git tree API for the audited commit returned `truncated=false` and 370 tree entries:

| Measure | Count | Evidence / method |
|---|---:|---|
| Tracked file blobs | 348 | Recursive Git tree; entries with `type=blob` |
| Directories | 22 | Recursive Git tree; entries with `type=tree` |
| Source files under `src/` | 15 | Path-prefix count |
| Test files under `tests/` | 57 | Path-prefix count; includes fixtures and JS test assets |
| Documentation files under `docs/` | 34 | Path-prefix count |
| Total tree entries | 370 | Recursive Git tree; 348 blobs + 22 trees |

These are path/type counts, not a claim that all 348 files have been read or reviewed. The test count is a file count, not a test-case count.

## 2. Targeted content review performed in this pass

The following files were retrieved from the repository and examined for their declared semantics and implementation boundaries:

| File | Review focus | Findings from this pass |
|---|---|---|
| `src/nova/core.py` | v0.1 module schema, operation registry, types, limits, validation/execution structure | Closed module/graph/node schemas; operation/type registries are implementation-owned; validator limits are distinct from interpreter execution budgets. |
| `src/nova/loops.py` | Loop semantics | `core.loop.fold` is body-first, scalar-only, non-nested, and errors rather than silently truncating at the advance limit. |
| `src/nova/regions.py` | Conditional regions | `core.region.if` is a pure scalar subset; both branches validate, only the selected branch executes; nesting cap is 16 and recursive graph references are rejected. |
| `src/nova/text.py` | Frontend scope | NOVA Text is a small line-oriented frontend; compile-time `repeat` expansion is not runtime looping. |
| `src/nova/wasm.py` | Backend boundary | WASM is a restricted experimental backend; it must reject unsupported types/operations rather than imply full parity. |
| `src/nova/receipt.py` | Receipt contract | Receipts are replay/reproducibility artifacts, not signatures or formal proofs. |
| `src/nova/errors.py` | Error representation | Current error surface is narrower than the proposed stable typed Core v1 error taxonomy. |
| `docs/CORE-V1-SEMANTIC-DESIGN.md` | Core v1 target | Working proposal; explicitly not frozen and broader than v0.1 implementation. |
| `docs/RFC-CONTROL-FLOW-001.md` | Control-flow proposal | Draft only; intentionally does not redefine existing v0.1 loop/conditional semantics. |
| `docs/DECISION_REGISTER.md` | Architectural decisions | Several material choices remain provisional or deferred, including implementation infrastructure, memory model, and agent protocol. |
| `docs/support-matrix.md` | Executor claims | Documents meaningful backend gaps and explicitly marks WASM conditional support partial. |
| `docs/FEATURE-STATUS.json` | Machine-readable status | Snapshot declares experimental v0.1 and not production-ready. |

This is a targeted review, not a line-by-line review of these files or a complete review of every repository file. The table records the scope actually examined.

## 2.1 Additional source-module review (follow-up pass)

The following eight remaining source modules were retrieved from the audited revision and examined at module level. This extends the source inventory review to all 15 paths under `src/nova/`; it does **not** claim a complete line-by-line proof, exhaustive symbol/reference analysis, or independent security audit.

| File | Review focus | Observed boundary / evidence |
|---|---|---|
| `src/nova/contracts.py` | Contract declaration report and CLI | Reports requires/ensures and flags literal ensures; it is an observability aid, not a judge of contract strength or correctness. |
| `src/nova/int64.py` | i64 operations and casts | Checked arithmetic, truncation-toward-zero division, explicit widening/narrowing; Python executors share this helper, while the browser uses a separate BigInt implementation. |
| `src/nova/obs.py` | Explorer archive reader | Strict archive/record schemas, duplicate and forbidden-key rejection, depth/size/count bounds; archive data is not executable Core IR. |
| `src/nova/cli.py` | User-facing interpreter CLI | Exposes interpreter-only budget and trace controls and rejects those controls for the Python backend; input syntax is intentionally limited to bool, integer, float, and arrays. |
| `src/nova/conformance.py` | Fixture loading and backend runner | Separates unsupported skips from passes; valid/invalid fixtures are run through an injected executor contract. |
| `src/nova/pybackend.py` | Generated Python lowering and execution | Validates before lowering, emits generated variables and literal-safe names, executes with empty builtins; it does not implement interpreter node tracing or execution Budget. |
| `src/nova/numeric.py` | Numeric/statistical operations | Includes finite f64 normalization, exact/scaled numeric fallbacks, SplitMix64 resampling, and explicit work checks for permutation/bootstrap/scan operations. |
| `src/nova/__init__.py` | Public package exports | Exports the v0.1 reference API only; this is not a stable SDK/ABI declaration. |

No new runtime defect was established by this module-level pass. The remaining source audit is cross-checking every public symbol, call path, operation registration, and test reference, followed by the broader test/docs/workflow review. Stage 0 remains partial.

## 3. Confirmed architectural boundaries to preserve during parallel work

1. v0.1 remains the compatibility baseline; do not silently redefine existing operation behavior.
2. `core.loop.fold` and the proposed Core v1 pre-test loop are different constructs. Migration requires explicit differential evidence.
3. `core.region.if` is not a general region/function system; its scalar/pure restrictions and depth limit remain in force.
4. The interpreter's optional `Budget` is not a cross-backend resource contract. Python backend and browser verifier do not enforce the same execution budget.
5. WASM support is partial; unsupported cases must remain explicit.
6. Capabilities and the current trace effect do not constitute a general sandbox or complete OS isolation.
7. Receipt replay, runtime contracts, independent replication, and formal proof are separate guarantees.

## 4. Known audit gaps — work still required

- No complete content review of all 348 tracked files has been performed.
- No complete cross-check of every public README, example, fixture, workflow, schema, benchmark, and implementation claim has been completed.
- No full symbol/reference/dead-code analysis has been performed.
- No complete audit of CI path filters, branch protection, dependency/security configuration, and release automation has been performed in this pass.
- No local test suite was executed as part of this inventory pass. Existing CI evidence is recorded separately in `FINDINGS.md`; it is not a substitute for a fresh run against a changed code commit.
- No claim is made that every defect or security issue has been found.

## 5. Next audit actions

1. Cross-check public functions and operation handlers across all 15 `src/nova/` modules against tests and conformance fixtures; the module-level review is recorded above.
2. Review all 57 `tests/` files and classify unit, property/fuzz, oracle, conformance, integration, and fixture coverage.
3. Review all 34 `docs/` files plus root README/FINDINGS/specification; reconcile every support and maturity claim against source and tests.
4. Review workflows, dependency manifests, schemas, examples, benchmarks, and Explorer integration.
5. Publish a path-by-path coverage ledger with `not inspected / inspected / cross-checked / tested` states and named evidence.
6. Convert verified discrepancies into focused issues/PRs; do not make speculative cleanup changes.

## 6. Acceptance criteria for W0 / Stage 0

W0 cannot be marked accepted until every tracked path is accounted for, all user-facing feature claims are reconciled against implementation and tests, the CI/security/release automation is reviewed, unresolved gaps are listed, and an independent reviewer can reproduce the inventory and trace the evidence. Stage 0 also retains its roadmap-level compatibility, governance, and baseline-freeze requirements.
