# S0-3 Naming / Status Definitions Audit

**Work item:** S0-3 (coordinator-assigned), naming/status definitions audit.  
**Date:** 2026-12-25  
**Branch:** `docs/s0-3-naming-audit-2026-12-25`  
**Scope:** docs-only audit. No code changes. No edits to `docs/ROADMAP-PROGRESS.md`, `docs/roadmap.md`, or README files (shared/coordinator-owned).  
**Method:** inspected governing docs at `main` baseline (`733d940...` per `docs/PARALLEL-EXECUTION-STATUS.json`); compared stage-name and status/completion vocabulary by direct source evidence.

## Sources inspected (evidence)

| Source | Role | Evidence used |
|---|---|---|
| `docs/ROADMAP-UNIVERSAL.md` | Strategic authority ("If a strategic direction differs, the universal roadmap governs" — `docs/roadmap.md` line 5) | Stage 0–18 definitions (lines 472-720), stray Stage 1 section (lines 819-828), parallel model section (lines 830-834), baseline/stage-0-not-complete statement (lines 800-804, 834). |
| `docs/roadmap.md` | Historical v0.1 / Track S detail (explicitly non-master) | Stage 0–7 headings (lines 21,35,51,69,75,81,87,93), duplicate Stage 4 (line 216), Track S S1–S7 (line 130+), status tracking vocabulary (lines 124-128). |
| `docs/ROADMAP-PROGRESS.md` | Item ledger (shared; read-only for this audit) | Status vocabulary `DONE/IN_PROGRESS/READY/BLOCKED` (line 5), item IDs `S0-*`/`S1-*`/`S2-*`/`S4-*`/`S5-*`/`S6-*`/`X-*` (lines 46-74), "Stage 0 is not complete" (line 84). |
| `docs/PARALLEL-EXECUTION-PLAN.md` | Parallel execution framework | Stage/workstream mapping (lines 15-28), status vocabulary (lines 68-78), "Stage 0 is not complete, Core v1 is not frozen" (line 84). |
| `docs/PARALLEL-EXECUTION-STATUS.json` | Live status board | `status_definitions` (lines 11-20), `baseline.stage_0_complete=false`, `baseline.core_v1_frozen=false` (lines 7-9), workstream statuses/stage_coverage. |
| `docs/FEATURE-STATUS.json` | Feature-level status | `status_definitions` implemented/partial/proposed/unsupported (lines 10-15); no stage names. |
| `docs/STAGE-0-CONTENT-AUDIT.md`, `docs/STAGE-0-TEST-COVERAGE-MAP.md` | Stage 0 artifacts | Stage 0 naming consistent with universal roadmap Stage 0; audit explicitly "inventory + targeted review, not full audit". |
| `docs/DECISION_REGISTER.md` | Decision records | No conflicting "Done/Complete" status vocabulary found. |

## Findings (contradictions / ambiguities)

### F1 — Stage number collision across governing docs (HIGH)

**Evidence:**
- `docs/ROADMAP-UNIVERSAL.md` defines the canonical maturity stages as **Stage 0–18** (section 18, lines 472-720). Examples: Stage 4 = "Native compiler and executable programs" (line 542), Stage 5 = "Standard library and package ecosystem" (line 554), Stage 6 = "FFI and migration ecosystem" (line 565), Stage 7 = "WebAssembly and web development" (line 576).
- `docs/roadmap.md` (historical detail, non-master per its own header) defines **Stage 0–7** with different meanings: Stage 4 = "Scheduling and parallel execution" (line 75), Stage 5 = "AI authoring and compact representation" (line 81), Stage 6 = "Security and formal semantics" (line 87), Stage 7 = "Hardware architecture research" (line 93).
- `docs/roadmap.md` also contains a **duplicate Stage 4**: "Stage 4 — Verifiable discovery (new focus)" (line 216), conflicting with its own Stage 4 at line 75 and with universal Stage 4.

**Risk:** "Stage 4/5/6/7 complete" is ambiguous without naming the governing document; agents/readers can attach evidence to the wrong stage.

**Normalized proposal (exact):**
- Canonical stage names are `Stage 0` ... `Stage 18` as defined in `docs/ROADMAP-UNIVERSAL.md` section 18 only.
- `docs/roadmap.md` Stage 0–7 headings are **legacy v0.1 track labels**; they MUST NOT be cited as universal-roadmap stage completion. Any future reference should prefix them as `Legacy v0.1 Stage N (roadmap.md)` until/unless that file is renamed/restructured by its owners.
- The duplicate `## Stage 4 — Verifiable discovery (new focus)` in `docs/roadmap.md` is a legacy naming collision; it should be treated as `Legacy Track S / Verifiable discovery slice` (not a universal stage). **BLOCKED on roadmap.md owner decision** (file is shared/coordinator-owned; this audit does not edit it).

### F2 — Duplicate "Stage 1" section inside the universal roadmap (MEDIUM)

**Evidence:**
- `docs/ROADMAP-UNIVERSAL.md` line 507: `### Stage 1 — Semantic core and specification freeze` (canonical Stage 1 in section 18).
- `docs/ROADMAP-UNIVERSAL.md` line 819: `## Stage 1 — Core v1 semantic design (started)` (a separate section after section 25, with different wording and status note).

**Risk:** two different "Stage 1" headings with different names/status phrasing ("specification freeze" vs "semantic design (started)") create false completion/progress signals.

**Normalized proposal (exact):**
- Canonical name: `Stage 1 — Semantic core and specification freeze` (section 18).
- The section at line 819 should be renamed in a docs-owned change to a non-stage heading, e.g. `## Core v1 semantic design (Stage 1 workstream, started)` or folded into section 18/26 cross-reference. **BLOCKED on ROADMAP-UNIVERSAL.md owner decision** (shared/coordinator-owned).

### F3 — Item ID prefixes do not map to a documented naming scheme (MEDIUM)

**Evidence:** `docs/ROADMAP-PROGRESS.md` uses IDs `S0-1/S0-2` (Stage 0 items), `S1-1..S1-4` (mix of Stage 1 / Track S1 language), `S2-*` (Track S2), `S3-*` (Track S3), `S4-*` (Track S4), `S5-*` (Track S5), `S6-*` (Track S6), `X-*` (Explorer interoperability) (lines 46-74). `docs/roadmap.md` defines Track S as S1–S7 (line 130) but does not define `S0-*` or `X-*` as item-ID prefixes, and the same lettered prefix style is visually confusable with "Stage".

**Risk:** readers may read `S4-1` as "Stage 4 item 1" when it is a Track S4/verification-track item; "S0-2" looks like a stage item but is ledger-internal.

**Normalized proposal (exact):**
- Use `Stage N` only for universal-roadmap stages 0–18.
- Use `Track S / S1-S7` only for the science/verification track in `docs/roadmap.md`.
- Use ledger item IDs as opaque IDs with a documented prefix table (proposal): `ST0-*` = universal Stage 0 items; `TS1-*..TS7-*` = Track S items; `XI-*` = Explorer interop items. **BLOCKED on naming migration decision** because renaming IDs would touch shared ledgers/history.
- Interim rule (no file rename): every ledger row MUST keep its human-readable "Roadmap item (section)" cell; consumers MUST NOT infer stage from ID prefix alone.

### F4 — Four incompatible status vocabularies (HIGH)

**Evidence:**

| Source | Vocabulary | "Done/complete" term |
|---|---|---|
| `docs/roadmap.md` line 126 | `Not started`, `In progress`, `Blocked`, `Complete (only when acceptance criteria pass)` | `Complete` |
| `docs/ROADMAP-PROGRESS.md` line 5 | `DONE`, `IN_PROGRESS`, `READY`, `BLOCKED` | `DONE` |
| `docs/PARALLEL-EXECUTION-PLAN.md` lines 68-78 / `docs/PARALLEL-EXECUTION-STATUS.json` lines 11-20 | `queued`, `researching`, `prototyping`, `implementing`, `blocked`, `in_review`, `accepted`, `complete` | `accepted` and `complete` (two levels) |
| `docs/FEATURE-STATUS.json` lines 10-15 | `implemented`, `partial`, `proposed`, `unsupported` | none (feature support, not completion) |

**Risk:** "Complete/DONE/implemented/accepted" are not equivalent. A feature can be `implemented` (limited executor scope) while the containing stage is not complete; a workstream can be `accepted` but not `complete`; a roadmap item can be `READY` (decision unblocked, not done).

**Normalized proposal (exact) — use by domain, no cross-domain reuse:**

1. **Universal stage / roadmap milestone status (governing):** use only `Not started | In progress | Blocked | Complete`.
   - `Complete` (stage/milestone): all exit criteria for that stage/milestone pass, with linked evidence, docs updated, and required review/CI gates satisfied. No percentage without measured exit criteria.
2. **Roadmap item ledger status (`ROADMAP-PROGRESS.md`):** keep existing `DONE | IN_PROGRESS | READY | BLOCKED` (already defined) but add an explicit mapping:
   - `DONE` = item success criterion met with linked evidence (equivalent to item-level Complete; does NOT imply stage Complete).
   - `IN_PROGRESS` = focused work started; exit criterion not met.
   - `READY` = decision/dependency blocker cleared or experimentally accepted per register; queued, not done.
   - `BLOCKED` = named external/decision/dependency prevents completion.
3. **Parallel workstream status (`PARALLEL-EXECUTION-PLAN/STATUS`):** keep the 8-state vocabulary; it applies to workstreams/artifacts only, not to stages/features.
   - `accepted` = acceptance criteria and required checks pass; integrated into main.
   - `complete` = exit criteria, evidence, documentation, and maintenance ownership satisfied (workstream lifecycle done).
   - Workstream `accepted/complete` MUST NOT be written as "Stage N complete".
4. **Feature/support status (`FEATURE-STATUS.json`):** keep `implemented | partial | proposed | unsupported`; it describes executor support/scope, never roadmap/stage completion.

**BLOCKED on owner decision:** adopting this mapping in shared docs requires coordinated edits to `ROADMAP-PROGRESS.md` / `roadmap.md` / README (shared/coordinator-owned).

### F5 — "Done/Complete" definition mismatch for the same concept (HIGH)

**Evidence:**
- `docs/roadmap.md` line 126: "Complete (only when acceptance criteria pass)."
- `docs/roadmap.md` line 19: "Each stage must produce a runnable or reviewable artifact and pass explicit acceptance criteria before the next stage is treated as complete."
- `docs/PARALLEL-EXECUTION-PLAN.md` line 76: "Complete: exit criteria, evidence, docs, and maintenance ownership satisfied."
- `docs/PARALLEL-EXECUTION-STATUS.json` line 19: "complete: All exit criteria, evidence, documentation, and maintenance ownership are satisfied."
- `docs/ROADMAP-PROGRESS.md` line 5: "DONE (success criterion met with linked evidence)".
- `docs/PARALLEL-EXECUTION-PLAN.md` also defines `Accepted` separately (line 75 / STATUS line 18), while roadmap/progress have no `Accepted` state.

**Risk:** an item can be called "done" with evidence but without maintenance ownership/review distinction; or "accepted" can be mistaken for "complete".

**Normalized proposal (exact):**

- **Item DONE / workstream accepted (integration-ready):** required checks pass, success/acceptance criteria met, evidence linked, integrated into main. May still lack maintenance-owner confirmation or follow-up docs closure.
- **Stage/workstream Complete (lifecycle-complete):** all exit criteria satisfied; evidence linked; docs (EN/AR where policy applies) updated; support/feature status updated where affected; maintenance ownership named; no open blocking defect for the claimed scope.
- **Stage Complete (universal roadmap stage):** every exit criterion in the relevant `ROADMAP-UNIVERSAL.md` stage section passes with reproducible evidence; independent review where the stage requires it (e.g. Stage 0/1 freeze gates). `stage_0_complete` / `core_v1_frozen` booleans in STATUS.json may be set true only when this definition is met.
- **Prohibited phrasing:** "DONE/Complete" without evidence link; "Stage N complete" when only a workstream/item is done; "frozen" when decision is `ACCEPTED-EXPERIMENTAL` only.

### F6 — Stage 0 / Core v1 "complete/frozen" signals are consistent but under-specified (LOW)

**Evidence:** `PARALLEL-EXECUTION-STATUS.json` sets `stage_0_complete=false`, `core_v1_frozen=false` (lines 8-9). Plan/status/roadmap-progress all state Stage 0 incomplete and Core v1 not frozen (plan line 84, progress lines 46/84). Universal roadmap Stage 0 exit criteria require independent review of baseline/spec claims and frozen v0.1 semantics (lines 480-505); Stage 1 requires freeze gates (lines 507-516).

**Risk:** low immediate contradiction, but no single machine-readable pointer defines the boolean-to-evidence rule.

**Normalized proposal (exact):**
- `stage_0_complete=true` requires: Stage 0 exit criteria in `ROADMAP-UNIVERSAL.md` satisfied + audit ledger closed (no uninspected required areas) + independent review recorded. Otherwise false.
- `core_v1_frozen=true` requires: C1–C14 accepted by independent review, Core v1 spec frozen, conformance/versioning rules active. `ACCEPTED-EXPERIMENTAL` alone is insufficient (already stated in progress/decision docs).

## Proposed normalized definitions (summary)

```text
Stage name
  = "Stage <0-18> — <exact universal-roadmap title>" from docs/ROADMAP-UNIVERSAL.md section 18.
  Legacy roadmap.md Stage 0-7 = "Legacy v0.1 Stage <N> (roadmap.md)" (non-canonical).
  Track S = "Track S / S<1-7>" science/verification track (roadmap.md), not universal stages.

Status domains (do not mix)
  Stage/milestone: Not started | In progress | Blocked | Complete
  Roadmap item ledger: DONE | IN_PROGRESS | READY | BLOCKED
  Workstream/artifact: queued | researching | prototyping | implementing | blocked | in_review | accepted | complete
  Feature/support: implemented | partial | proposed | unsupported

Done/Complete
  item DONE / workstream accepted = criterion met + evidence linked + required checks pass + integrated (item/workstream scope only).
  workstream/stage lifecycle complete = accepted + exit criteria satisfied + docs/evidence/ownership closed.
  universal Stage N complete = universal-roadmap exit criteria satisfied with reproducible evidence + required independent review.
  Never use DONE/Complete for READY/proposed/partial/experimental-only states.
```

## Unresolved / needs decision (BLOCKED)

| ID | Decision needed | Owner | Why blocked |
|---|---|---|---|
| D1 | Rename/remove duplicate `## Stage 4 — Verifiable discovery (new focus)` in `docs/roadmap.md` and label legacy stages. | roadmap.md owner/coordinator | Shared/coordinator-owned file; edit not allowed in this task. |
| D2 | Rename/remove stray `## Stage 1 — Core v1 semantic design (started)` in `docs/ROADMAP-UNIVERSAL.md` or reframe as non-stage heading. | universal-roadmap owner/coordinator | Shared/coordinator-owned file. |
| D3 | Adopt cross-doc status mapping and add a single "status vocabulary" pointer section in shared docs. | docs coordinator | Requires edits to shared files (roadmap/progress/plan/README). |
| D4 | Decide whether to migrate ledger item ID prefixes (`S0-*`/`S1-*`/`X-*`) to unambiguous prefixes. | coordinator + ledger owner | Would touch shared ledger/history; migration risk. |
| D5 | Add machine-readable rule linking `stage_0_complete`/`core_v1_frozen` booleans to exit-criteria evidence. | status-board owner | Requires STATUS.json schema/owner agreement. |

## Suggested validation

- This audit is docs-only. No runtime tests were required.
- Optional consistency check: `python -m unittest tests.test_s0_3_naming_audit -v` (only reads docs; added in this branch if present).

## Out of scope / non-actions

- No edits to `docs/ROADMAP-PROGRESS.md`, `docs/roadmap.md`, README files.
- No code/runtime behavior changes.
- No status promotion for any stage/workstream/item.
- No merge.
