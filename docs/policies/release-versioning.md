# Release and versioning policy

**Status:** Active project policy for NOVA (Stage 0 baseline).  
**Applies to:** the `nova-architecture` package, the NOVA Core graph format, conformance fixtures, receipts, CLI tools, docs, and release artifacts in this repository.  
**Source of truth for implemented behavior:** code, tests, conformance, CI evidence, and [FINDINGS.md](../../FINDINGS.md). This policy defines how changes are versioned and released; it does not by itself make a feature implemented, stable, or proven.

## 1. Version baseline

- The current package version is `0.1.0` (declared in `pyproject.toml`).
- NOVA is an **experimental v0.1 prototype**. A `0.x` version is not a production-stability promise.
- Format identifiers are versioned independently where they already exist (for example `nova.graph/0.1`, receipt formats, archive/experiment/catalog formats). A format version changes only by the rules in this policy.

## 2. Versioning scheme

NOVA uses **Semantic Versioning 2.0.0** (`MAJOR.MINOR.PATCH`) for the package/release version, with explicit 0.x rules:

- **0.y.z (current stage):** any release may contain breaking changes. Breaking changes MUST still be documented with migration notes, compatibility impact, and evidence.
- **MAJOR** (after 1.0): incompatible semantic/API/format contract changes.
- **MINOR** (after 1.0): backward-compatible capability additions.
- **PATCH**: backward-compatible fixes, docs/evidence corrections, and non-semantic hardening that does not change accepted contracts.

Pre-release identifiers (`-alpha.N`, `-beta.N`, `-rc.N`) may be used when a release candidate needs public testing. Build metadata (`+...`) MUST NOT be used to express semantic differences.

## 3. What counts as a breaking change

A change is breaking when an existing documented/accepted consumer may need to change code, data, or workflow, including:

- Core graph semantic change (operation meaning, typing, validation, determinism class, error category/code contract where documented as stable).
- Conformance fixture meaning change, or removing/rewriting a passing fixture without a versioned compatibility decision.
- Receipt/archive/experiment/catalog format incompatibility.
- CLI command/flag/exit-contract change that breaks documented use.
- Removing or renaming a public module/API without deprecation/migration path.
- Tightening validation that rejects previously accepted valid inputs, unless the old acceptance was a documented defect and the fix is recorded as a compatibility note.

In 0.x, breaking changes are allowed only with explicit notes; they are never silent.

## 4. Release gates

A release/tag MUST NOT be cut unless all applicable gates pass and evidence is recorded:

1. **Tests:** relevant unit/integration tests pass locally or in CI; full suite for release candidates.
2. **Conformance:** interpreter/backend/WASM conformance runs recorded for the supported surface; unsupported cases remain explicitly unsupported (no silent pass).
3. **Security/quality checks:** repository security/quality audit is green or has a documented, accepted risk.
4. **Docs:** README/FINDINGS/support matrix/roadmap notes updated for user-visible behavior; no stale claims.
5. **Evidence:** commands, results, commit/run IDs, and limits are captured (see contribution/RFC/evidence policy).
6. **No fake evidence:** missing hardware/service/approval/data is reported as a blocker or partial result, not as passing evidence.
7. **Human accountability:** protected releases, trust changes, and security exceptions require explicit maintainer approval.

## 5. Release artifact contents

Every release record (tag notes or release document) must include:

- Version and date.
- Source commit SHA.
- Summary of changes and compatibility impact (including "none" explicitly).
- Migration/deprecation notes when applicable.
- Evidence links: CI run(s), test commands/results, conformance results, and relevant change notes.
- Known limits / unsupported surfaces / blockers.
- Security notes for capability, sandbox, parser, or supply-chain relevant changes.

## 6. Compatibility and deprecation

- The v0.1 baseline behavior is governed by the compatibility baseline / Stage 0 evidence when recorded; changes against it must be explicit.
- Deprecated behavior gets: a notice in docs, a migration path, a target removal version/milestone, and tests covering both the warning/deprecation path and the replacement where feasible.
- Experimental/accepted-experimental decisions (see Decision Register) are not frozen guarantees; they must be labeled as experimental until the freeze/review gate is met.

## 7. Format and schema evolution

- New required fields in an existing format version are breaking unless the version is bumped.
- Optional fields may be added only when old readers remain fail-closed on unknown meaning-bearing fields as required by project invariants.
- Unknown operation IDs/versions/fields/types/effects must not be guessed or silently ignored.
- Format/schema changes require conformance fixtures (valid and invalid) and documentation updates.

## 8. Rollback and correction

- If a released claim is found false, publish a correction in FINDINGS/release notes; do not silently rewrite history.
- If a release has a defect, prefer a forward fix release with regression tests; yanked releases must be marked with reason and evidence.

