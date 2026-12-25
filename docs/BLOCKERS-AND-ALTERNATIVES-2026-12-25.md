# Blockers and Alternatives (2026-12-25)

**Scope:** All roadmap items currently BLOCKED / DEFERRED / WAITING (dependency-gated) as of `origin/main` `f92361b` (2026-12-25). Source of truth: `docs/ROADMAP-PROGRESS.md`, `docs/ROADMAP-UNIVERSAL.md`, `docs/DECISION_REGISTER.md`, `docs/CORE-V1-DECISION-QUEUE.md`, `docs/CORE-V1-EXPERIMENTAL-ADRS.md`, `docs/explorer-integration.md`, `docs/S0-1-EVIDENCE-PACKAGE.md`.
**Rule:** No item below is marked DONE. No requirement is deleted. `ACCEPTED-EXPERIMENTAL` decisions are not frozen and not independently reviewed (S0-1 remains unmet).

## DECISIONS NEEDED FROM USER

1. **S0-1 freeze gate (maintainer + independent reviewers):** confirm whether/when to schedule independent review of the C1-C14 experimental directions (ADR-0014–ADR-0027) and what counts as "second independent verifier/runtime" for the freeze criterion. No code can close S0-1 without this.
2. **S2-5 implementation proposal approval:** approve (or amend) a concrete S2-5 proposal before implementation (method, API shape, calibration oracle, acceptance fixtures). The decision direction is accepted experimentally (ADR-0030) but the roadmap records "proposal required before implementation".
3. **S2-3 chi-square portable method:** select/approve a named portable chi-square p-value algorithm + rounding contract (and independent oracle/vectors) that satisfies ADR-0028 (no libm transcendental / named correctly-rounded method). Without this, chi-square cannot be re-added.
4. **MDM1.org owner approval (S2-4 / S4-4):** obtain explicit owner sign-off to open a separate reviewed PR in `md1god/MDM1.org` and agree on the shared fixture contract / verifier endpoint boundary (ADR-0033, `docs/explorer-integration.md`). NOVA-side preparation is allowed; no MDM1.org edit is allowed without approval.
5. **S4-6 signatures (deferred):** decide whether to lift the deferral (ADR-0034) and, if so, choose signature scheme, key lifecycle, dependency policy, and receipt-envelope change. If kept deferred, confirm "no authorship claim" remains the contract.
6. **S5-5/S5-6 proof tooling (deferred):** decide whether to lift the deferral (ADR-0035) and, if so, select proof assistant/SMT kernel, trusted base, supported theorem classes, and proof-object encoding. If kept deferred, confirm proof claims remain out of scope.
7. **WASM/u64 support scope:** decide priority/target for browser/WASM `u64` support (S1-3 partial). Current behavior is fail-closed/unsupported in WASM; deciding "not now" is acceptable if recorded.

---

## Status vocabulary (from ledger)

- `BLOCKED` — external approval, deferred decision, or other named dependency prevents completion; evidence linked.
- `DEFERRED` — insufficient evidence or prerequisites / maintainer-deferred decision (decision register).
- `WAITING` / dependency-gated — used below for items whose work is queued behind prerequisite implementations or approvals (ledger may label these `READY` or `BLOCKED`; the gating dependency is named explicitly).

---

## 1. S0-1 — Review and freeze v0.1 core semantics (Stage 0)

- **Ledger status:** BLOCKED.
- **Blocker:** Independent review has not accepted frozen v0.1 semantics; decisions C1-C14 are only `ACCEPTED-EXPERIMENTAL` (ADR-0014–ADR-0027); no second independent verifier/runtime exists (`docs/ROADMAP-PROGRESS.md`, `docs/S0-1-EVIDENCE-PACKAGE.md`).
- **Why it blocks:** The freeze gate requires an accepted frozen semantic package and independent review/second implementation evidence. Experimental acceptance is explicitly not a freeze and not independent review.
- **What can be done now (no approval):** keep the evidence package current (`docs/S0-1-EVIDENCE-PACKAGE.md`); add/refresh conformance and cross-runtime agreement tests for already-implemented semantics; prepare a reviewer checklist mapping C1-C14 to normative text, tests, and conformance IDs; record open deltas as explicit non-freeze notes.
- **Safe alternative/partial path (preserves acceptance criteria):** treat S0-1 as a staged freeze: publish a "review candidate" bundle (normative docs + ADRs + conformance + test evidence) without claiming frozen status; freeze only after independent sign-off. This preserves the acceptance criterion ("Independent review accepts frozen v0.1 semantics").
- **Exact user decision needed:** appoint/confirm independent reviewer(s) and define the required second independent verifier/runtime artifact; confirm freeze scope (which C-items/versions are in v0.1).
- **Proposed next action / owner:** Maintainer to schedule review and name reviewer(s); agent/contributor to keep evidence bundle reproducible and link command outputs; reviewer(s) to issue accept/reject with cited deltas.

## 2. S2-3 — chi-square (partially landed; chi-square sub-item BLOCKED)

- **Ledger status:** BLOCKED (partial). `core.stats.fisher_exact` and `core.stats.bootstrap_ci.median` landed with independent references; `core.stats.chi_square` remains absent.
- **Blocker:** Portable chi-square p-value algorithm/rounding contract (ADR-0028 / C3 transcendental boundary). Prior chi-square used `math.erfc` (libm transcendental), conflicting with the no-transcendental/correctly-rounded portability contract.
- **Why it blocks:** Without a named portable algorithm and rounding/cross-platform vectors, a chi-square p-value cannot be guaranteed bit-stable across supported runtimes and would violate the accepted experimental transcendental boundary.
- **What can be done now (no approval):** keep Fisher exact and median bootstrap (already landed) covered by conformance/oracles; draft a chi-square design note comparing portable candidates (e.g., pure rational/integer exact tail for small tables, or a named polynomial/rational approximation with fixed rounding and ULP-bounded vectors) against ADR-0028; collect independent oracle vectors (SciPy/reference) for fixed fixtures.
- **Safe alternative/partial path (preserves acceptance criteria):** ship chi-square statistic value (exact arithmetic where possible) separately from p-value only if the contract names the p-value as unavailable pending approved method — but do not claim S2-3 complete. Preferred partial: add `core.stats.chi_square.statistic` (deterministic) plus a deferred `p_value` contract note; re-add p-value only with named algorithm+vectors. This preserves the final criterion (Fisher/chi-square and additional bootstrap statistics with independent oracle).
- **Exact user decision needed:** approve the portable p-value method/rounding contract and the required oracle/vector set.
- **Proposed next action / owner:** Maintainer selects method contract; contributor implements behind that contract with cross-runtime vectors and independent oracle tests; reviewer checks ADR-0028 compliance.

## 3. S2-4 — Explorer structural permutation test as NOVA conformance target

- **Ledger status:** BLOCKED.
- **Blocker:** MDM1.org owner approval and a separate reviewed PR; shared fixture contract (`docs/ROADMAP-PROGRESS.md`, ADR-0033, `docs/explorer-integration.md`).
- **Why it blocks:** The acceptance criterion requires Explorer JavaScript and NOVA to produce identical numbers for the same data/seed. NOVA cannot edit MDM1.org or declare cross-repo agreement without the owner's reviewed change.
- **What can be done now (no approval):** maintain the NOVA-side fixture contract proposal in `docs/explorer-integration.md`; add NOVA-side structural-permutation operation/fixtures only on the NOVA side with explicit seed/tie/statistic semantics; prepare a golden fixture file that an Explorer PR could consume unchanged.
- **Safe alternative/partial path (preserves acceptance criteria):** implement and test the NOVA-side permutation computation against a committed local fixture (NOVA-vs-NOVA determinism) and publish the fixture as the proposed cross-repo contract; mark cross-repo agreement pending. Do not claim "identical to Explorer" until the MDM1.org PR lands and vectors match.
- **Exact user decision needed:** MDM1.org owner approval to open a separate reviewed PR and agreement on fixture fields (dataset_id, data, permutations, seed, statistic, expected values, tie/seed rules).
- **Proposed next action / owner:** Maintainer/MDM1.org owner to approve PR boundary; NOVA contributor to provide fixture + NOVA-side test; Explorer contributor to wire the same fixture in a separate reviewed MDM1.org PR.

## 4. S2-5 — Power and minimum-detectable-effect estimation (proposal/approval gate)

- **Ledger status:** READY in ledger, but WAITING on an approved implementation proposal before coding (roadmap "proposal required before implementation (see user request)"; ADR-0030 accepted experimentally).
- **Blocker:** No user-approved implementation proposal/method contract for the S2-5 operation surface (inputs/outputs, seeded simulation method, calibration oracle, acceptance tolerances).
- **Why it blocks:** Implementing without an approved proposal risks drifting from the accepted experimental direction and creates rework on a statistical API that must be deterministic and calibratable.
- **What can be done now (no approval):** draft the proposal document (operation names, graph inputs, seed/iteration semantics, supported test families, calibration oracle, deterministic rounding/ordering rules, conformance fixtures); collect calibration references (e.g., G*Power / SciPy / analytic cases) as offline evidence.
- **Safe alternative/partial path (preserves acceptance criteria):** land a proposal + fixture/oracle plan first; implement smallest deterministic slice (one test family, fixed seed protocol) with independent calibration vectors; expand only after the first slice matches oracle. This preserves "Power/MDE operations with documented method and calibration oracle".
- **Exact user decision needed:** approve the S2-5 proposal (or specify required changes) before implementation.
- **Proposed next action / owner:** Contributor drafts proposal; user/maintainer approves; contributor implements after approval.

## 5. S3-1 — FFT/filter and n-gram/frequency operations (dependency-gated)

- **Ledger status:** READY, WAITING on dependencies (queued after S1-2/S1-4).
- **Blocker:** Prerequisite implementations missing: S1-2 (Unicode strings/versioned Arabic normalization) and S1-4 (matrices; documented reproducible transcendental decision/operations). Also depends on C3/C11 and transcendental policy (experimentally accepted, not frozen).
- **Why it blocks:** Text n-gram/frequency needs the versioned Unicode/Arabic normalization contract (S1-2); FFT/filter paths need the numeric container/transcendental contract (S1-4 / ADR-0028). Building without them would create incompatible ad-hoc types/semantics.
- **What can be done now (no approval):** specify operation contracts and fixtures that consume S1-2/S1-4 outputs; prototype pure-integer/fixed-vector frequency counts on existing `bytes`/i32 inputs where semantics are already clear; prepare deterministic FFT test vectors and oracle-generation scripts gated behind the ADR-0028 method decision.
- **Safe alternative/partial path (preserves acceptance criteria):** split into independent slices: (A) bytes/n-gram frequency operations on existing types now (if contract is explicit), (B) Unicode/Arabic n-grams after S1-2, (C) FFT/filter after S1-4/transcendental contract. Only claim the corresponding slice; keep full S3-1 criterion open until all required operations/conformance land.
- **Exact user decision needed:** none beyond existing experimental ADRs; prioritization decision only (whether to unblock S1-2/S1-4 first, per queue).
- **Proposed next action / owner:** Contributor follows queue (S1-2/S1-4 first) or proposes an explicitly scoped bytes-only n-gram slice; maintainer confirms slice scope.

## 6. S3-2 — Capability-gated File.Read / Audio.Read effects (dependency-gated)

- **Ledger status:** READY, WAITING on dependencies (queued after S1-2/S1-4 and C8/C9).
- **Blocker:** Prerequisite implementations/contracts missing: S1-2/S1-4 types; C8 authority lifecycle and C9 isolation are experimentally accepted but the concrete File/Audio effect operations and host capability contracts are not implemented.
- **Why it blocks:** File/Audio reads require stable data representations (strings/bytes/matrices/audio containers) and an enforceable capability lifecycle/isolation model. Without them, effects would be unsafe or semantically unstable.
- **What can be done now (no approval):** draft the effect contract (capability names, request shapes, host-grant interface, error taxonomy, deterministic metadata limits, audit/receipt assumptions) aligned with C8/C9; add negative conformance fixtures for missing/denied/revoked capabilities using existing effect-test patterns.
- **Safe alternative/partial path (preserves acceptance criteria):** implement a narrow `File.Read`-only slice first (bytes output, explicit capability, no path traversal, deterministic error mapping), with Audio.Read deferred but not removed. Keep S3-2 open until both required effects meet the criterion.
- **Exact user decision needed:** none for the experimental direction; maintainer should confirm acceptable host scope/roots for File.Read and audio container format for Audio.Read before implementation.
- **Proposed next action / owner:** Contributor drafts File.Read/Audio.Read capability contract proposal; maintainer confirms scope; implement after S1-2/S1-4 prerequisites land.

## 7. S4-2 — Executable archives/export (dependency-gated)

- **Ledger status:** READY, WAITING on X-3 implementation.
- **Blocker:** Depends on X-3 (typed stream/tensor operation contract/implementation) and on S4-1 being done (S4-1 is done; X-3 is not).
- **Why it blocks:** "Observations become runnable graphs" requires a typed operation contract for observation/stream/tensor data (X-3). Without X-3, archive-to-graph conversion has no stable typed target.
- **What can be done now (no approval):** define the archive-to-graph mapping document for the existing NOVA-OBS archive fields; add round-trip fixtures for metadata-only/archive envelope handling; prototype conversion for already-supported scalar/vector cases behind an explicit unsupported boundary.
- **Safe alternative/partial path (preserves acceptance criteria):** implement a minimal exporter/importer for scalar numeric observation subsets with strict fail-closed rejection for unsupported stream/tensor payloads; document the supported subset. Keep S4-2 open until typed observation-to-graph and graph-to-archive conversion meets the full criterion.
- **Exact user decision needed:** none beyond queue/order; confirm subset boundary when X-3 lands.
- **Proposed next action / owner:** Contributor lands X-3 first (per queue), then implements S4-2 on top.

## 8. S4-3 — Replay experiment from archive to identical Finding (dependency-gated)

- **Ledger status:** READY, WAITING on S4-2.
- **Blocker:** Depends on S4-2 implementation; experiment archive format not yet defined in code (`docs/ROADMAP-PROGRESS.md`).
- **Why it blocks:** Replay-to-identical-Finding requires a runnable/exportable archive format (S4-2) and a defined experiment archive schema. Without S4-2 there is nothing executable to replay.
- **What can be done now (no approval):** define the "identical Finding" comparison contract (canonical fields, allowed metadata exclusions, digest rules); prepare replay harness tests using existing receipt/replay infrastructure and mock archive inputs.
- **Safe alternative/partial path (preserves acceptance criteria):** implement replay for the minimal S4-2 subset first, with golden Finding fixtures and byte/field-level comparison rules; fail closed for unsupported archive features. Keep S4-3 open until an independent replay from archive alone reproduces identical Finding for the supported scope.
- **Exact user decision needed:** confirm the definition of "identical Finding" (which fields are canonical vs. metadata).
- **Proposed next action / owner:** Maintainer confirms identity contract; contributor implements after S4-2.

## 9. S6-1 — Experiment-operation catalog and validated manual proposal workflow (dependency-gated)

- **Ledger status:** READY, WAITING on S4-3 (and operation catalog/replay path).
- **Blocker:** Depends on S4-3 replay; requires machine-readable experiment-operation catalog and manual proposal workflow not yet implemented (`docs/ROADMAP-PROGRESS.md`, ADR-0032).
- **Why it blocks:** The workflow must validate and replay proposals; without S4-3 replay there is no end-to-end judge for "proposal -> validated -> replayed". The catalog also needs stable operation surfaces.
- **What can be done now (no approval):** build a machine-readable catalog from existing operation registry/JSON schemas (read-only artifact); define the proposal JSON schema and validator; implement local validation-only proposal checks (schema, capability/effect constraints, no ambient model execution) before replay exists.
- **Safe alternative/partial path (preserves acceptance criteria):** deliver in two slices: (A) catalog + proposal schema + local validator (no execution trust claim), (B) replay/judge after S4-3. Keep S6-1 open until validated/replayed model-proposal workflow is complete.
- **Exact user decision needed:** none; ADR-0032 already fixes no-ambient/paid model execution and local validation/replay. Maintainer may confirm catalog publication location.
- **Proposed next action / owner:** Contributor starts catalog/proposal-schema slice now (dependency-light); wire replay after S4-3.

## 10. S4-4 — Explorer integration: submit receipt, re-execute, show verified/failed (Stage 4)

- **Ledger status:** BLOCKED.
- **Blocker:** MDM1.org owner approval and separate reviewed PR (`docs/ROADMAP-PROGRESS.md`, ADR-0033, `docs/explorer-integration.md`).
- **Why it blocks:** The UI/bridge change lives in MDM1.org, outside this repo; NOVA must not edit external repos without owner approval and review.
- **What can be done now (no approval):** keep NOVA-side verifier CLI/API behavior stable and documented; publish a minimal verifier contract (input: receipt JSON; output: verified/failed/unsupported + problems) in docs; prepare example receipts/fixtures for Explorer UI tests.
- **Safe alternative/partial path (preserves acceptance criteria):** provide a local/manual integration path (user runs `nova-verify`/web verifier and pastes result) documented as interim; do not claim Explorer UI integration done. Real closure requires the approved MDM1.org PR showing submit/replay/result.
- **Exact user decision needed:** MDM1.org owner approval for separate reviewed PR and agreement on verifier endpoint/invocation boundary.
- **Proposed next action / owner:** Maintainer/MDM1.org owner approves boundary; Explorer-side contributor implements PR; NOVA contributor supplies stable verifier contract/fixtures.

## 11. S4-6 — Optional signatures for authorship (Stage 4)

- **Ledger status:** BLOCKED (decision DEFERRED).
- **Blocker:** Security scheme/key lifecycle decision; dependency policy; receipt schema change. Maintainer instruction (2026-12-25) defers optional signatures (ADR-0034) (`docs/ROADMAP-PROGRESS.md`, `docs/DECISION_REGISTER.md`).
- **Why it blocks:** Signatures affect security, dependency surface, key management, and receipt schema compatibility. A wrong choice would create unverifiable or insecure authorship claims.
- **What can be done now (no approval):** keep receipts explicitly non-authorship ("receipts do not prove authorship"); document threat model boundaries; design a detached-signature envelope draft that does not change v0.1/v0.2/v0.3 receipt verification semantics.
- **Safe alternative/partial path (preserves acceptance criteria):** specify an optional, detached signature sidecar (not embedded semantic mutation) with algorithm/key-id metadata and verification command; prototype only after deferral is lifted. This preserves the criterion ("Optional signature envelope with documented key/signature scheme and cross-runtime verification") without breaking existing receipts.
- **Exact user decision needed:** lift/keep deferral; if lifted, choose scheme (e.g., Ed25519), key lifecycle/trust model, dependency policy, and envelope format.
- **Proposed next action / owner:** Maintainer decision; security-minded contributor drafts ADR + threat-model delta; implementation only after decision.

## 12. S5-5 — Machine-checked semantics for stable core with SMT/proof assistant

- **Ledger status:** BLOCKED (decision DEFERRED).
- **Blocker:** Proof assistant/solver selection; human formal-methods work. Maintainer instruction (2026-12-25) defers proof assistant/SMT selection (ADR-0035).
- **Why it blocks:** Machine-checked semantics require a chosen kernel/toolchain, trusted base, and a stable semantic target. Choosing prematurely risks binding proof effort to the wrong semantics or tool.
- **What can be done now (no approval):** continue strengthening executable evidence (conformance, property tests, differential oracles, contract proofs for restricted cases); keep semantics documents precise and test-linked; isolate small proof-candidate fragments (pure bool/i32/i64 arithmetic) with explicit assumptions.
- **Safe alternative/partial path (preserves acceptance criteria):** produce a "proof-ready" semantic spec package (canonical core subset, trusted-base statement, theorem candidates) without selecting a tool; when deferral lifts, map that package to the chosen kernel. Do not claim machine-checked semantics until a checker exists.
- **Exact user decision needed:** lift/keep deferral; if lifted, select proof assistant/SMT, trusted kernel, and supported theorem classes.
- **Proposed next action / owner:** Maintainer decision; formal-methods contributor prepares scope/theorem candidate list; implementation after decision.

## 13. S5-6 — Machine-checkable proof objects attached to findings

- **Ledger status:** BLOCKED (depends on deferred S5-5).
- **Blocker:** S5-5 proof kernel/checker not selected; only a draft JSON envelope schema exists and no checker verifies proof validity (ADR-0035, ADR-0012).
- **Why it blocks:** Proof objects cannot be meaningfully "machine-checkable" without a checker/kernel and a stable proof-object format. Attaching unchecked objects would create false assurance.
- **What can be done now (no approval):** keep proof/evidence vocabulary separate (ADR-0005/ADR-0012); refine the draft envelope schema as documentation-only (proposition, digest, assumptions, checker identity fields) and add negative fixtures for stale/mismatched artifacts.
- **Safe alternative/partial path (preserves acceptance criteria):** define schema + negative validation for proof envelopes now (structure only), explicitly labeled "unchecked / no verifier"; add real checker verification only after S5-5. This preserves the final criterion ("Verifier checks exact evidence objects attached to findings").
- **Exact user decision needed:** same as S5-5 (lift deferral and select kernel/checker/format).
- **Proposed next action / owner:** Blocked behind S5-5 owner decision; contributor can prepare schema/negative-fixture draft in the meantime.

## 14. WASM `u64` (S1-3 partial sub-item)

- **Ledger status:** S1-3 is BLOCKED overall (units/uncertainty remain). The `u64` computable type is partially landed for interpreter/Python backend/conformance; Browser/WASM is fail-closed/unsupported for `u64`.
- **Blocker:** WASM/browser implementation/support for `u64` is not implemented; units of measure and uncertainty also remain unimplemented library-layer design items (S1-3).
- **Why it blocks:** Cross-runtime support is incomplete: browser/WASM cannot execute `u64` graphs, so the "u64 computable type" is not portable across all advertised runtimes. Units/uncertainty lack an approved library-layer contract.
- **What can be done now (no approval):** keep WASM fail-closed (no silent wrong result) and document unsupported status; add/maintain negative browser/WASM conformance expectations for `u64`; implement WASM `u64` lowering/verification using existing bigint/i64 patterns where safe; draft units/uncertainty library contract separately.
- **Safe alternative/partial path (preserves acceptance criteria):** treat as two slices: (A) WASM `u64` parity (interpreter/Python/browser/WASM + conformance), (B) units/uncertainty library layer (separate contract). Do not mark S1-3 complete until both slices meet the criterion. Preserve fail-closed behavior until WASM support lands.
- **Exact user decision needed:** prioritize WASM `u64` parity vs. units/uncertainty first; confirm whether WASM `u64` is required for S1-3 closure or tracked as an explicit sub-gate.
- **Proposed next action / owner:** Contributor implements WASM `u64` slice with conformance; maintainer confirms units/uncertainty contract scope.

---

## Queue-waiting items (not externally blocked; dependency/order gated)

These are **READY / WAITING** in the implementation queue, not blocked by external approval or deferred decisions, but they cannot be completed out of order without risking contract drift. They are included for completeness.

| Item | Status | Waiting on | Safe now (no approval) | Next action / owner |
|---|---|---|---|---|
| S0-2 Exact control-flow, memory, error, serialization rules | READY (WAITING) | Queue order after S2-2/S2-1; ADR-0014/0017/0019/0020 experimental | Draft normative rule text/tests incrementally for already-implemented areas; keep rules test-linked | Contributor drafts rules per accepted-experimental ADRs; maintainer reviews |
| S2-1 Ownership/lifetime and deterministic cleanup rules/tests | READY (WAITING) | C7 experimental decision (ADR-0020); queue order | Add tests/docs for current deterministic resource behavior; avoid claiming frozen model | Contributor implements after queue prerequisites |
| S2-2 Cancellation and richer error propagation | READY (WAITING) | C6/C9 experimental (ADR-0019/0022); queue order | Document current error/cancel behavior; add negative tests for existing paths | Contributor implements per ADR-0019/0022 |
| X-3 Typed stream/tensor operation contract | READY (WAITING) | C3/C11 experimental; queue position (unblocks S4-2) | Draft minimal typed op contract + fixtures for observation vectors/tensors | Contributor drafts/implements contract first in queue slot |
| S1-2 Unicode strings + versioned Arabic normalization | READY (WAITING) | C1/C3 experimental; queue order | Prepare Unicode/normalization fixtures and versioned fixture format | Contributor implements after X-3/S4-2/S4-3/S6-1 queue items as scheduled |
| S1-4 Matrices; documented transcendental decision | READY (WAITING) | C3/ADR-0028 experimental; queue order | Draft matrix op contract and transcendental algorithm/rounding notes | Contributor implements after S1-2/S1-3 slice |

## Evidence / references

- `docs/ROADMAP-PROGRESS.md` (item ledger, queue, status vocabulary)
- `docs/DECISION_REGISTER.md` (ADR-0007/0008/0012/0034/0035 deferrals; open decisions)
- `docs/CORE-V1-DECISION-QUEUE.md` (C1-C14 experimental status; signatures/proof deferred)
- `docs/CORE-V1-EXPERIMENTAL-ADRS.md` (experimental ADRs)
- `docs/explorer-integration.md` (S2-4/S4-4 coordination contract, approval boundary)
- `docs/S0-1-EVIDENCE-PACKAGE.md` (freeze gate evidence)
- `docs/S4-1-NOGIL-VALIDATION.md` (related S4-1 evidence; S4-1 itself is not blocked)
- `docs/conformance/` and `tests/` (existing evidence base referenced by ledger)

## Non-claims

- This document does not mark any item DONE.
- This document does not freeze any C1-C14 decision.
- This document does not authorize MDM1.org edits, signature adoption, or proof-tool selection.