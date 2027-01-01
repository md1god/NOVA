# Library review, maintenance, and deprecation policy (U5-5)

Status: active (v0.1 policy). Scope: NOVA standard library and official packages.

## 1. Review requirements

- Every new stdlib module/package change lands with: API summary, deterministic behavior notes, failure modes, security/capability impact, tests, and a `docs/changes/<id>.md` record when roadmap-tracked.
- Public API additions require a contract review: naming, types/errors, determinism, resource bounds, and portability (interpreter/compiled/WASM/native as applicable).
- Breaking API changes require an RFC (see `docs/policies/contribution-rfc-evidence.md`) and a migration note.
- Maintainers review for: correctness, evidence (tests/benchmarks/oracles), no hidden network/ambient authority, dependency/license/SBOM impact, and docs/support-matrix updates.
- Minimum merge evidence: green required CI, no weakened tests, changelog/record entry, and owner review for protected paths.

## 2. Maintenance

- Each maintained package/module declares an owner, support level (`experimental`, `supported`, `deprecated`), and target platforms/backends.
- Bug fixes require a regression test. Security fixes require an advisory note in the SBOM/vulnerability-advisory flow (`tools/nova_sbom.py`) when applicable.
- Dependencies are pinned/recorded by lock metadata; updates require passing tests and updated lock/SBOM evidence.
- Unsupported/abandoned components are marked `experimental` or `deprecated` in docs/status manifests; they are not silently removed.

## 3. Deprecation

- Deprecation requires: reason, replacement/migration path, first deprecated version, earliest removal version/date window, and runtime/docs warning.
- Minimum window: at least one minor release cycle (or 90 days for time-based releases) before removal, unless a security/legal issue forces faster action.
- Deprecated APIs keep tests for the supported window; removal only after migration notes and status-manifest update.
- Removal is recorded in release notes, roadmap/change records, and support matrix/feature manifest.

## 4. Evidence / enforcement

- Policy conformance is checked by `tests/test_library_governance_policy.py`.
- Package supply-chain artifacts follow `src/nova/supply_chain.py` and `tools/nova_sbom.py`.
