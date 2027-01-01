# Community library ecosystem and governance model (U18-6)

## Governance
- Roles: maintainer, reviewer, contributor, security steward, release steward.
- Decisions: lazy consensus for routine changes; RFC required for breaking/public contract/security changes (`docs/policies/contribution-rfc-evidence.md`).
- Ownership: CODEOWNERS/maintainer list per package; orphaned packages marked unmaintained.
- Security: private report channel, coordinated disclosure, advisory publication.
- Releases: signed/reproducible release policy (`tools/nova_release_check.py`, `tools/nova_sbom.py`).

## Ecosystem model
- Official packages live under `packages/` with `nova.package.json` manifest.
- Community packages register via a machine-readable index entry (name, version, repo, license, owner, support level, checksum).
- Admission: manifest valid, license declared, SBOM/provenance possible, no forbidden network behavior in tests.
- Maintenance: semver, deprecation window per `docs/policies/library-governance.md`, security response SLA.

## Current state / missing
- Governance docs and local manifest/index validation exist.
- Missing for completion: real external community maintainers, public package registry, moderation/abuse process in operation, published community packages.
