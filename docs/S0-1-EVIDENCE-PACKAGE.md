# S0-1 evidence package (Stage 0 / Core v1 freeze readiness)

**Status:** Evidence package only. **S0-1 is BLOCKED (not done, not frozen).**  
**Snapshot:** 2026-12-25  
**Baseline commit (origin/main):** `4e3e1e2` (`feat: add receipt v0.3 trusted-base and effect assumptions (#133)`)  
**Scope:** Docs-only packaging of existing evidence and explicit gaps for Stage 0 / S0-1 closure. No code or semantic behavior changes.

## Purpose

This document packages the evidence that exists for Stage 0 and the missing evidence required before S0-1 can be closed. It is intentionally conservative:

- It does **not** mark S0-1 done.
- It does **not** declare v0.1 Core semantics frozen.
- It does **not** record an independent review.
- It does **not** claim a second independent verifier/runtime satisfies the freeze gate.

## Authoritative references (read-only)

- Roadmap Stage 0 / S0-1: `docs/roadmap.md` (Stage 0 — "Review and freeze v0.1 core semantics" is unchecked).
- Roadmap ledger: `docs/ROADMAP-PROGRESS.md` (S0-1 = `BLOCKED`; S0-2 = `READY`).
- Decision register: `docs/DECISION_REGISTER.md` (C1-C14 directions recorded as `ACCEPTED-EXPERIMENTAL`; still open/deferred items listed).
- Core v1 decision queue: `docs/CORE-V1-DECISION-QUEUE.md` (C1-C14 accepted-experimental, not frozen; freeze gate stated).
- Experimental ADRs: `docs/CORE-V1-EXPERIMENTAL-ADRS.md` (ADR-0014–ADR-0027 accepted-experimental; ADR-0034/0035 deferred).
- Stage 0 audit: `docs/STAGE-0-CONTENT-AUDIT.md` / `.ar.md` (partial audit; Stage 0 not complete).
- Support/feature snapshot: `docs/support-matrix.md`, `docs/FEATURE-STATUS.json`.
- Threat/proof boundaries: `docs/THREAT_MODEL.md`, `docs/PROOF-ARTIFACTS-001.md`.

## S0-1 ledger status (current)

From `docs/ROADMAP-PROGRESS.md`:

| ID | Roadmap item | Status | Success criterion | Depends on | Evidence / blocker |
|---|---|---|---|---|---|
| S0-1 | Review and freeze v0.1 core semantics (Stage 0) | BLOCKED | Independent review accepts frozen v0.1 semantics | Independent reviewers; frozen C1-C14 and independent implementations | Decisions C1-C14 are only `ACCEPTED-EXPERIMENTAL` (ADR-0014–ADR-0027); no independent review or second independent verifier/runtime exists. Freeze gate remains unmet. |

This package does not change that status.

## Evidence that exists (Stage 0 / S0-1 relevant)

| Area | Evidence artifact(s) | What it shows | What it does NOT show |
|---|---|---|---|
| Baseline implementation | `src/nova/` (15 modules), `spec/` (`NOVA-IR-v0.1.md`), `docs/architecture.md` | v0.1 reference implementation/spec baseline exists (validator, interpreter, NOVA Text subset, Python lowering, receipts, browser verifier, WASM subset, conformance runner). | Not a frozen Core v1 contract; not an independent review sign-off. |
| Stage 0 inventory/audit | `docs/STAGE-0-CONTENT-AUDIT.md`, `docs/STAGE-0-CONTENT-AUDIT.ar.md`, PR #125 (`docs: record Stage 0 module audit`) | Partial repository inventory and targeted source-module review recorded; acceptance criteria for W0/Stage 0 explicitly not met. | Not a complete content review of all tracked files; not Stage 0 completion. |
| Core v1 design/queue | `docs/CORE-V1-SEMANTIC-DESIGN.md`, `docs/CORE-V1-DECISION-QUEUE.md` (+ .ar), `docs/DECISION_REGISTER.md` | Decision areas C1-C14 and freeze gate are explicit; experimental directions recorded after maintainer decision. | No decision is frozen; no independent review completed; C13 not satisfied. |
| Experimental decisions | `docs/CORE-V1-EXPERIMENTAL-ADRS.md`, PRs #131/#132 (`docs: record experimental Core v1 decisions and implementation order`) | Maintainer-accepted prototype directions for ADR-0014–ADR-0033; ADR-0034/0035 deferred. | "ACCEPTED-EXPERIMENTAL" is not "frozen" and not independent review; S0-1 remains blocked. |
| Conformance corpus | `conformance/valid/*`, `conformance/invalid/*` (129 cases total per ledger), `src/nova/conformance.py`, `tests/test_conformance.py`, `tests/test_conformance_agreement.py` | Shared valid/invalid fixtures run against interpreter and Python backend; WASM reports supported/unsupported explicitly. | Not normative cross-language agreement for a frozen v1 scope; no second independent verifier/runtime without shared semantic helper code. |
| Test baseline (recorded) | `docs/ROADMAP-PROGRESS.md` baseline verification; CI/workflow evidence referenced in repo docs/FINDINGS | Baseline recorded as 486 tests OK at `cbab4b8aa63b9581bd4ac806400822c000f333bf`; conformance 129/129 interpreter, 129/129 Python backend, WASM 93/129 supported 36 unsupported 0 failed. | Not a fresh run against this docs-only change; not independent review; not a freeze decision. |
| Cross-runtime artifacts | `src/nova/pybackend.py`, `web/nova-verify.mjs`, `src/nova/wasm.py`, `tests/test_browser_*`, `tests/test_wasm_*` | Multiple execution/verification surfaces exist with differential tests in-tree. | Browser verifier / WASM are not recorded as the independent second verifier/runtime required by C13/freeze gate; semantic independence is not established here. |
| Reproducibility/evidence boundaries | `src/nova/receipt.py`, `docs/PROOF-ARTIFACTS-001.md`, `tests/test_receipt.py` | Receipts are reproducibility artifacts with explicit trust-boundary metadata (v0.3 path). | Receipts are not formal proof, not authorship proof, not sandbox proof, and not semantic freeze evidence. |
| Security/capability boundary | `docs/THREAT_MODEL.md`, `src/nova/capabilities.py` (and related tests) | Threat model and capability checks exist for narrow effect slice. | Not a general sandbox; not OS-enforced isolation; not sufficient for freeze/safety closure claims. |

## Missing evidence for S0-1 closure (explicit)

The following are required/missing before S0-1 can be considered for closure. This list is blocking-aware and not exhaustive of all future Stage 0 work.

1. **Independent review recorded** — MISSING.
   - No reviewer sign-off, review record, or issue/PR approval trail is packaged here that satisfies "Independent review accepts frozen v0.1 core semantics".
2. **Freeze declaration** — MISSING / NOT FROZEN.
   - C1-C14 directions are `ACCEPTED-EXPERIMENTAL` only (ADR-0014–ADR-0027). No freeze decision exists.
3. **Second independent verifier/runtime** — MISSING (per freeze gate / C13).
   - C13 requires a second independent verifier/runtime without sharing semantic helper code and cross-language agreement on normative vectors before v1 freeze. This is not satisfied/recorded as satisfied.
4. **Normative cross-implementation conformance agreement** — MISSING for freeze.
   - In-tree differential coverage exists, but freeze-gate-level independent cross-language agreement on the declared normative suite is not recorded.
5. **Exact rules complete and reviewed for S0-2 scope** — PARTIAL / NOT DONE.
   - S0-2 (exact control-flow, memory, error, serialization rules) is `READY` in the ledger, not `DONE`; experimental directions exist but implementation/spec/tests/review are not packaged as complete.
6. **Stage 0 audit completion** — MISSING / PARTIAL.
   - `docs/STAGE-0-CONTENT-AUDIT.md` states: "No complete content review of all 348 tracked files has been performed" and "Stage 0 is not complete".

## S0-1..S0-5 closure checklist (mapped to evidence)

The checklist below uses S0-1..S0-5 as the requested Stage 0 closure mapping. It is a packaging checklist, not a claim of completion. Ledger IDs are referenced where applicable.

| Checklist ID | Stage 0 closure item | Status | Evidence artifacts / PRs / tests | Missing for closure |
|---|---|---|---|---|
| S0-1 | v0.1 core semantics independently reviewed and accepted | BLOCKED / MISSING | Ledger S0-1 (`docs/ROADMAP-PROGRESS.md`); decision process in `docs/DECISION_REGISTER.md`; C1-C14 queue (`docs/CORE-V1-DECISION-QUEUE.md`); ADRs 0014-0027 (`docs/CORE-V1-EXPERIMENTAL-ADRS.md`, PRs #131/#132). | Independent reviewer(s) named; review record/sign-off; findings resolved or explicitly accepted; no independent review recorded. |
| S0-2 | v0.1 core semantics frozen (only after S0-1 evidence) | BLOCKED / NOT FROZEN | Freeze gate in `docs/CORE-V1-DECISION-QUEUE.md`; ledger S0-1 blocker; ADR status vocabulary (`ACCEPTED-EXPERIMENTAL` != frozen). | Explicit freeze decision for declared scope; frozen versioned serialization/error contract; migration from v0.1 tested; freeze gate criteria met. |
| S0-3 | Exact control-flow, memory, error, serialization rules specified and tested | READY / PARTIAL (NOT DONE) | Ledger S0-2 (`docs/ROADMAP-PROGRESS.md`, depends on ADR-0014/0017/0019/0020); `spec/NOVA-IR-v0.1.md`; `docs/CORE-V1-SEMANTIC-DESIGN.md`; `docs/RFC-CONTROL-FLOW-001.md`; tests incl. `tests/test_loop.py`, `tests/test_regions.py`, `tests/test_receipt.py`, `tests/test_conformance*.py`, `tests/test_contract_*.py`. | Normative exact rules completed for declared scope; tests for all four areas as frozen contract; independent review/freeze. |
| S0-4 | Second independent verifier/runtime and cross-implementation agreement | BLOCKED / MISSING | Existing surfaces: `src/nova/core.py` (interpreter), `src/nova/pybackend.py`, `web/nova-verify.mjs`, `src/nova/wasm.py`; conformance agreement tests (`tests/test_conformance_agreement.py`); browser/WASM tests. C13 in `docs/CORE-V1-DECISION-QUEUE.md`. | A second independent verifier/runtime **without sharing semantic helper code**; independent cross-language agreement on normative conformance suite; C13 satisfied; evidence recorded. (Existing browser verifier is not packaged here as meeting that independence/freeze-gate requirement.) |
| S0-5 | Stage 0 exit criteria satisfied with reproducible evidence | BLOCKED / PARTIAL | Stage 0 audit (`docs/STAGE-0-CONTENT-AUDIT.md`); baseline test/conformance record (`docs/ROADMAP-PROGRESS.md`); support matrix/feature status; conformance fixtures/tests. | Full tracked-file audit coverage; all user-facing claims reconciled; CI/security/release automation reviewed; independent implementer consistency demonstrated; unresolved gaps closed or explicitly deferred with evidence. |

## Suggested ledger update (PR body only; do not apply to shared ledger in this PR)

Do not mark S0-1 done. Suggested wording for a future ledger update (only after evidence exists):

- `S0-1`: keep `BLOCKED` until independent review is recorded, C1-C14 freeze decision is made for declared scope, and C13/second independent verifier-runtime evidence is recorded. This PR adds an evidence package only.
- Optional note: add `docs/S0-1-EVIDENCE-PACKAGE.md` as packaging artifact; no status promotion.

## Evidence packaging boundaries

- This file is a packaging/index artifact. It does not create new runtime evidence.
- No claim is made that all defects/security issues are found.
- No claim is made that v0.1 semantics are frozen.
- No claim is made that independent review occurred.
- No claim is made that a second independent verifier/runtime meets the C13 freeze-gate requirement.
