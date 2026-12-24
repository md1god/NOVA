# NOVA Parallel Execution Program

**Status:** Execution framework established; workstreams opened for parallel discovery and implementation. This does not mark any roadmap stage complete.
**Snapshot:** 2026-12-25
**Baseline:** `main` at `c7aa8f9654a5472afd10a039817c2d80e99cf505` (experimental v0.1).

## 1. Operating decision

Stages 0–18 are no longer treated as a strictly serial queue. Research, requirements, threat analysis, interface design, prototypes, test design, benchmarks, documentation, and independent review can start concurrently. Implementation can also proceed in isolated workstreams when assumptions and interfaces are explicit. Integration, compatibility freezes, release claims, and production readiness remain gated by upstream evidence.

**Parallel does not mean dependency-free.** A downstream prototype may explore an unresolved design, but it must be labeled experimental and cannot silently establish canonical semantics.

## 2. Workstreams opened

| ID | Workstream | Roadmap coverage | Start now | Integration constraint |
|---|---|---|---|---|
| W0 | Baseline, inventory, evidence | Stage 0; all stages | Full content inventory, stale-claim audit, CI/evidence ledger, ownership map | Distinguish inspected, tested, and inferred |
| W1 | Core semantics/specification | Stage 1; sections 4–6 | Canonical encoding, IDs, source maps, control flow, types, errors, memory/effects/resources | No Core v1 freeze before independent implementations and conformance agree |
| W2 | Language/front ends | Stage 2 | Grammar alternatives, diagnostics, module/function prototypes, authoring experiments | All front ends lower to one versioned Core contract |
| W3 | Compiler/backends | Stages 4, 7, 13; sections 7, 16 | Capability model, compiler framework comparison, differential harness, target prototypes | Reject unsupported semantics; no parity claim without conformance |
| W4 | Runtime/memory/security | Stage 3; Stage 12 security; section 14 | Ownership/aliasing, resource model, threat model, OS isolation experiments | Language checks are not a sandbox; enforceable isolation is tested separately |
| W5 | Standard library/packages/interop | Stages 5–6; sections 8–9 | API inventory, package threat model, ABI and binding experiments | Stable Core/ABI contracts before compatibility promises |
| W6 | SDK/tooling/developer experience | Stage 8; section 10 | CLI audit, schema generation, editor/LSP research | Consume canonical schemas; avoid duplicate semantic catalogs |
| W7 | Discovery/reproducibility/proof | Stage 11–12; section 13 | Provenance, experiment manifests, replication, proof/receipt taxonomy | Receipts, runtime checks, evidence, and formal proofs remain distinct |
| W8 | Agent interoperability | Stage 14; section 12 | Provider-neutral artifacts, patch/test/review envelopes, agent conformance scenarios | Agents propose; deterministic validation and repository policy decide acceptance |
| W9 | Application/hardware destinations | Stages 9–10, 15–17; sections 11, 16 | Feasibility and vertical-slice designs for web, mobile, games, science, embedded, OS, hardware | No production claim before runtime, library, backend, and security gates |
| W10 | Governance/compatibility/ecosystem | Stage 18; sections 19–21 | RFC/ADR, versioning, release criteria, contribution and maintenance policy | Protected changes and releases require review and evidence |

## 3. First parallel deliverables

Each workstream must produce a reviewable artifact, not a vague progress statement:

1. **W0 Audit ledger:** file inventory and review coverage, code/test/docs ownership, stale claims, current CI evidence, uninspected areas.
2. **W1 Semantic decision queue:** unresolved Core v1 decisions, alternatives, risks, compatibility effects, acceptance tests.
3. **W2 Language brief:** grammar and diagnostics requirements, competing examples, parser tests.
4. **W3 Backend parity plan:** feature coverage, shared vectors, unsupported behavior, target/toolchain comparison.
5. **W4 Safety brief:** threat actors, assets, trust boundaries, resource abuse, isolation options, falsifiable escape tests.
6. **W5 Ecosystem map:** standard-library domains, package trust requirements, ABI priorities, binding experiments.
7. **W6 Toolchain map:** CLI, formatter, LSP, debugger, profiler, test runner, schema generation, editor integration.
8. **W7 Evidence model:** provenance, replication protocol, null-result handling, receipt/proof boundary.
9. **W8 Agent protocol draft:** versioned artifacts, roles, permissions, validation, failure/replay cases.
10. **W9 Vertical-slice matrix:** prerequisites and smallest useful end-to-end prototype per destination.
11. **W10 Governance package:** RFC/ADR templates, review gates, release checklist, compatibility/deprecation policy.

A workstream is not technically active merely because it is listed: record its artifact, maintainer, status, and evidence link in the tracker.

## 4. Dependency and integration gates

- **G0 Baseline truth:** identify exact base commit and relevant tests; unknown areas stay marked unknown.
- **G1 Semantic contract:** prototypes may use labeled drafts; canonical behavior requires an accepted spec decision and conformance vectors.
- **G2 Backend parity:** each claimed backend passes shared cases or explicitly reports unsupported.
- **G3 Safety boundary:** no hostile-code safety claim without enforceable isolation, resource controls, and adversarial tests.
- **G4 Ecosystem contract:** packages, FFI, and standard-library APIs declare versioning, ownership, effects, errors, and trust assumptions.
- **G5 Evidence integrity:** reproducibility receipts do not prove task intent, truth, authorship, or formal correctness.
- **G6 Release readiness:** docs, compatibility, migration, security, reproducible builds, and CI evidence match the released artifact.

## 5. Branching, review, and merge policy

1. One focused branch/PR per coherent work package; no giant cross-stage branch.
2. Parallel work may share a baseline; update against current main and rerun affected tests before integration.
3. Never write the same file concurrently. Assign one integration owner for shared specs, manifests, and support matrices.
4. Code/behavior changes update English and Arabic README/docs in the same change, plus feature status, support matrix, and FINDINGS when affected.
5. Do not merge code with failed, missing, or unreviewed required checks. Mark docs-only changes clearly; do not claim path-filtered code tests ran.
6. Preserve working implementations; any replacement needs migration evidence and equivalent tests.
7. PR count, changed lines, and number of opened tracks are not completion metrics.

## 6. Status vocabulary

- **Queued:** scope recorded; no artifact.
- **Researching:** sources, alternatives, and requirements being gathered.
- **Prototyping:** isolated experiment exists; not canonical/production-ready.
- **Implementing:** focused code/docs change in progress.
- **Blocked:** named dependency or evidence gap prevents progress.
- **In review:** artifact and tests available for independent review.
- **Accepted:** acceptance criteria and required checks pass; integrated into main.
- **Complete:** exit criteria, evidence, docs, and maintenance ownership satisfied.

A stage may contain work in several states. Do not assign a percentage unless it is calculated from measurable exit criteria.

## 7. Initial truthful status

- This documentation change establishes the execution framework and opens W0–W10 for parallel work; it does not claim their technical deliverables are complete.
- Existing v0.1 implementation and previously recorded CI results remain the baseline; this plan does not rerun or extend those tests.
- Full content-level audit remains incomplete. Stage 0 is not complete, Core v1 is not frozen, and later destination stages are not production implementations.
- The next cycle must attach concrete artifacts and evidence to each workstream before promoting status beyond Queued/Researching.

## 8. Relationship to the roadmap

This program changes **execution order**, not technical ambition or acceptance criteria. Numbered stages describe maturity and dependencies; workstreams are parallel operating lanes. One workstream may contribute to several stages, and one stage may receive work from several workstreams.

The live status board is [PARALLEL-EXECUTION-STATUS.json](PARALLEL-EXECUTION-STATUS.json). Update it when evidence changes a workstream state.

See [Universal roadmap](ROADMAP-UNIVERSAL.md), [Core v1 design](CORE-V1-SEMANTIC-DESIGN.md), [Feature status](FEATURE-STATUS.json), [Support matrix](support-matrix.md), and [FINDINGS](../FINDINGS.md).


## Current W0/W1 artifacts

- [Stage 0 content audit and coverage ledger](STAGE-0-CONTENT-AUDIT.md) ([Arabic](STAGE-0-CONTENT-AUDIT.ar.md)) — inventory plus targeted review only; the full audit remains open.
- [Core v1 semantic decision queue](CORE-V1-DECISION-QUEUE.md) ([Arabic](CORE-V1-DECISION-QUEUE.ar.md)) — C1–C14 decisions remain open; no v1 freeze is implied.


## W2–W4 research artifacts

- [Parallel research briefs](PARALLEL-RESEARCH-W2-W4.md) ([Arabic](PARALLEL-RESEARCH-W2-W4.ar.md)) — current frontend, backend-parity, runtime, memory, and security evidence plus next experiments. Research only; no new runtime feature is claimed.


## W5–W7 research artifacts

- [Parallel research briefs](PARALLEL-RESEARCH-W5-W7.md) ([Arabic](PARALLEL-RESEARCH-W5-W7.ar.md)) — standard library/packages/FFI, developer tooling/SDK, and provenance/reproducibility/proof boundaries.


## W8–W10 research artifacts

- [Parallel research briefs](PARALLEL-RESEARCH-W8-W10.md) ([Arabic](PARALLEL-RESEARCH-W8-W10.ar.md)) — agent protocol, application/hardware vertical slices, and enforceable governance/compatibility policy.
