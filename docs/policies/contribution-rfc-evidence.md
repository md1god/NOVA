# Contribution, RFC, and evidence policy

**Status:** Active project policy for NOVA (Stage 0 baseline).  
**Applies to:** code, docs, specs, tests, conformance, workflows, and research artifacts in this repository.  
**Source of truth for implemented behavior:** code, tests, conformance, CI evidence, and [FINDINGS.md](../../FINDINGS.md). This policy defines how work is proposed and evidenced; it does not turn a proposal into an accepted or implemented feature.

## 1. Contribution rules

### 1.1 Scope and ownership

- Keep changes small and scoped to one task/issue/decision. One PR should cover one coherent task and its required tests/docs/evidence.
- Do not overlap with active owned files or in-flight task ownership. If a task declares owned files, changes outside that scope require explicit coordination.
- Do not rename/move/delete files unless required; preserve unrelated user/agent work.
- Never add secrets, credentials, private keys, tokens, or copied private data to the repository or logs.

### 1.2 Code and test integrity

- Do not weaken, skip, delete, or silently loosen tests to make a change pass.
- Bug fix: add a failing regression test first when feasible, then fix.
- New behavior: add tests in the same change.
- Keep changes consistent with existing structure, naming, style, and module boundaries.
- Prefer fail-closed behavior for unknown/unsupported semantics, malformed input, and missing authority.

### 1.3 Required PR contents

A task/feature PR must include, when applicable:

- The implementation/spec change.
- Tests covering the change.
- Updated docs for user-visible behavior (README/support matrix/roadmap notes as required).
- A change note under `docs/changes/<TASK-ID>.md` when the task/workflow requires it.
- A FINDINGS.md entry in the same PR when something is finished, verified, or found.
- Exact commands run and their results (or CI run evidence).

For policy/spec-only tasks, "tests" may include automated checks that verify required policy artifacts/sections exist and remain machine-locatable.

## 2. Review and acceptance

- Human review is required for protected behavior: semantic contract changes, security boundaries, release/trust decisions, and irreversible cleanup.
- A green test run is necessary but not sufficient for claims beyond what was tested.
- "Accepted-experimental" decisions are not frozen and not independently reviewed unless explicitly stated with evidence.
- Maintainers may reject or request changes for missing evidence, unclear scope, hidden breaking changes, or unverifiable claims.

## 3. RFC policy

Use an RFC for non-trivial changes to semantics, formats, compatibility, security model, determinism, proof/evidence contracts, or public interfaces.

### 3.1 When an RFC is required

- New Core operation family or semantic rule change.
- Format/schema version or compatibility contract change.
- Capability/effect/security model change.
- Determinism, resource accounting, or error taxonomy contract change.
- Proof/receipt/evidence model change that affects external claims.

Small bug fixes, docs corrections, and narrowly scoped implementation work that does not change an accepted contract do not require an RFC.

### 3.2 RFC location and naming

- Store RFCs under `docs/` as `RFC-<TOPIC>-<NNN>.md` (or an existing established naming pattern for the area).
- Keep the RFC number/topic stable once published; superseding RFCs get a new document.

### 3.3 Required RFC sections

Every RFC must include:

- **Status:** draft / proposed / accepted-experimental / accepted / rejected / deferred / superseded.
- **Problem:** what is unclear or missing.
- **Proposal:** exact contract/behavior being proposed.
- **Alternatives:** considered options and why not chosen.
- **Compatibility/migration:** impact on existing graphs, receipts, tools, and docs.
- **Security/safety impact:** authority, resource, determinism, and abuse considerations.
- **Evidence/validation plan:** tests, conformance fixtures, oracles, benchmarks, or review needed.
- **Limits/open questions:** what is not solved.

### 3.4 RFC lifecycle

- **draft:** authoring/exploration; not accepted.
- **proposed:** ready for review.
- **accepted-experimental:** may be prototyped; not frozen.
- **accepted:** approved for the stated scope/version.
- **rejected/deferred/superseded:** closed with rationale.

Acceptance of an RFC is not implementation evidence. Implementation evidence is recorded separately (tests/conformance/FINDINGS/change note).

## 4. Evidence policy

### 4.1 Evidence before claims

No feature, fix, benchmark, or scientific result is "done" because code exists or an agent says so. Claims must be backed by reproducible evidence and scoped limits.

### 4.2 What counts as evidence

Acceptable evidence (use the strongest applicable):

- Passing automated tests with command and result.
- Conformance runs showing supported/unsupported/fail counts.
- Deterministic receipt generation/verification or replay checks.
- Independent oracle/differential comparisons.
- CI run IDs/URLs for the tested commit.
- Reproducible benchmark/workflow artifacts with machine/command metadata.
- Reviewed docs/spec diffs for policy/spec tasks.

Not evidence by itself: prose claims, unverifiable screenshots, "should work", or generated output without a check.

### 4.3 FINDINGS and change notes

- Update [FINDINGS.md](../../FINDINGS.md) in the same PR when something is finished, verified, or discovered.
- Record limits and negative results, not only successes.
- Change notes (`docs/changes/<ID>.md`) must state scope, commands/results, limits, and STATUS (`complete` or `partial`).

### 4.4 No fake evidence / blockers

- Never fabricate test results, CI runs, benchmarks, approvals, hardware results, or external data.
- If part of a task needs unavailable hardware/service/human decision/private data, complete the possible part, name the blocker, and mark STATUS as `partial` with a proposal/blocker note when required.
- Do not mark roadmap items complete without linked evidence.

### 4.5 Evidence labels

Use precise labels:

- **Implemented:** code + tests exist.
- **Verified:** checked by an independent means or recorded run.
- **Reproduced:** same result obtained again from stated inputs/commands.
- **Proposed/Designed:** documented only; not implemented.
- **Blocked/Partial:** cannot be fully completed; blocker named.

A receipt or passing run is reproducibility/execution evidence, not proof of scientific truth, authorship, host honesty, or universal correctness.

