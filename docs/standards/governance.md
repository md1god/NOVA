# NOVA versioning, compatibility, deprecation, and RFC governance (v0.1)

**Status:** published process document, 2026-12-31. It defines how the NOVA
language, Core Graph formats, ABI, runtime bridges, package formats, and agent
protocol contracts are versioned and changed. It does not itself freeze any
format; the contract inventory and maturity of each format are recorded in
[`specifications.md`](specifications.md). Procedural rules here are normative
for contributors; security incident handling is in
[`security-response.md`](security-response.md).

## 1. Scope and repository decision-making

- Decisions are made in public on the `md1god/NOVA` repository: issues for
  problem statements and proposals, pull requests for reviewed changes, and
  [`docs/DECISION_REGISTER.md`](../DECISION_REGISTER.md) for durable design
  decisions. No private roadmap or verbal decision overrides the repository.
- A change is accepted when required checks pass, at least one maintainer
  approves it, and any unresolved objection has been answered in the pull
  request or in an RFC. Maintainers may request an RFC for any semantic,
  compatibility, or security-sensitive change.
- Protected normative inputs (`spec/`, `docs/spec/`, `docs/standards/`,
  `.github/`) change only through an explicit reviewed pull request. A code
  change MUST NOT edit tests, specs, or expected values to hide a failure.
- Every substantial change carries a change note under `docs/changes/` and
  evidence (tests, fixtures, or reproducible commands). A task is marked
  `STATUS: complete` only with that evidence; otherwise it is `partial` with a
  named blocker or `proposed`.
- Executable checks that guard public contracts include
  `tests/test_public_spec_coverage.py`, `tools/diff_guard.py`, generated
  schemas under `schemas/`, and conformance/vector tests. Regenerate derived
  files instead of hand-editing them, and keep negative tests proving
  unsupported or malformed inputs fail closed.

## 2. Format identifiers and versioning

1. Public format and record identifiers use
   `nova.<family>/<major>.<minor>` (the historical
   `nova.receipt/0.1`-`0.3` spelling is grandfathered). The identifier is part
   of the wire contract and appears in the record's `format` field.
2. **Patch (editorial):** wording clarifications, examples, and non-normative
   notes do not change an identifier and MUST NOT change bytes, validation
   rules, or expected outputs. Errata are recorded in the change note.
3. **Minor:** optional, capability-negotiated additions MAY be introduced only
   where the contract explicitly permits open extension or version
   negotiation. Current closed records (receipts, proof artifacts, agent
   artifacts, package manifest/lock) reject unknown fields, so adding a field
   to them requires a new major identifier or a new family, not a minor bump.
4. **Major:** any change to required fields, defaults, validation rules,
   canonical bytes, digest preimages, numeric semantics, error semantics, or
   security properties requires a new major identifier. Existing major
   identifiers MUST NOT be redefined in place.
5. A new identifier MUST have a normative document, machine-readable schema
   where applicable, positive and negative tests, and an entry in
   `docs/standards/specifications.md`. Unknown identifiers and unknown
   operations MUST be rejected or reported as `unsupported`; silent
   approximation or best-effort parsing is forbidden.
6. Digests (for example SHA-256 over canonical JSON) provide integrity of
   bytes under the hash. They are not signatures, authentication, authorship,
   or proof of correctness unless a separate contract supplies and verifies
   that mechanism.

### 2.1 Maturity levels

| Level | Meaning | Required evidence |
|---|---|---|
| `draft` | Design under discussion; semantics may change | Document plus prototype/tests or an RFC |
| `candidate` | Semantics intended to stabilize; change requires RFC | Normative text, tests/vectors, at least one reference implementation |
| `stable` | Compatibility promise applies | Normative text, conformance vectors, compatibility tests, deprecation policy |
| `deprecated` | Still accepted, replacement named, removal scheduled | Deprecation notice, migration guidance, compatibility tests |
| `retired` | No longer accepted; MUST fail closed | Removal record and negative tests |

Promotion or demotion is recorded in `docs/standards/specifications.md` and a
change note. Two independent implementations are an explicit goal for
`stable` (see `U18-3`), not a claim made by this document.

## 3. Compatibility rules

- Readers MUST validate closed field sets, required keys, limits, and format
  identifiers; unknown fields in closed records are rejected unless the
  contract explicitly declares an open extension point.
- Existing accepted inputs MUST keep their meaning: an old record that was
  valid and produced a result MUST NOT become invalid or produce a different
  result under a newer release of the same major identifier. Bug fixes that
  change a result require a new major or a documented security exception.
- Error codes and categories are part of the contract surface. A stable error
  code MUST NOT be reused with a different meaning; new failure modes get new
  codes or documented payloads.
- Backends that cannot reproduce declared semantics MUST report `unsupported`
  or reject the input. Cross-backend differences are bounded by the declared
  contract and covered by differential or conformance tests.
- Compatibility is checked by running the existing suite and golden vectors,
  not by rewriting expectations. If a contract intentionally breaks, the PR
  names the new identifier, the old identifier's deprecation entry, and the
  migration path.

## 4. Deprecation and removal

1. A deprecation proposal is a pull request that names: the deprecated
   identifier/operation, the replacement, the reason, the migration steps, and
   the planned removal version or date. It is recorded in
   `docs/standards/specifications.md` in the same PR.
2. **Minimum window:** a deprecated identifier remains accepted for at least
   **90 days and two minor releases (or one major release, whichever is
   longer)** after the deprecation notice. Security-critical removal may be
   shortened only with a published advisory and maintainer approval.
3. During the window, deprecation warnings MUST NOT change results or
   validation behavior, and compatibility tests MUST continue to cover the old
   identifier. The replacement MUST be documented before deprecation starts.
4. Removal happens only in a new major version or by retirement of the
   identifier. The removal PR deletes obsolete code paths and updates tests to
   assert the retired identifier fails closed; it never silently accepts the
   identifier and ignores it.
5. Deprecated is not removed: removing a deprecation early, reversing a
   removal, or extending a window is itself a reviewed governance change.

## 5. RFC process

An RFC is required for changes to semantics or to this process that cannot be
expressed as a simple bug fix or additive, already-specified contract slice.
RFCs live under `docs/rfcs/RFC-NNNN-short-name.md` (the historical
`docs/RFC-CONTROL-FLOW-001.md` is grandfathered). An RFC moves through these
states:

| State | Meaning |
|---|---|
| `proposed` | Open for review and revision |
| `accepted` | Approved direction; implementation may proceed and MUST cite the RFC |
| `implemented` | Reference implementation and tests merged; contract maturity recorded |
| `rejected` | Not accepted; rationale retained |
| `withdrawn` | Author abandoned the proposal; rationale retained |
| `superseded` | Replaced by a newer RFC, which is linked |

Every RFC MUST contain these sections: **Summary**, **Motivation**,
**Specification** (including normative MUST/MUST NOT rules and error
behavior), **Compatibility** (impact on existing formats and migration),
**Security and privacy**, **Alternatives considered**,
**Conformance and test plan**, and **Unresolved questions**. Acceptance requires maintainer
consensus in the RFC pull request with no unresolved blocking objection, and
changes to accepted semantics require a new or amended RFC. Accepted code
without an accepted RFC for a semantic change is not a stable contract.

## 6. Process changes and review

- This document changes by pull request with maintainer review; revisions
  record their date and status in the header. It may be superseded by a newer
  governance document linked from this file.
- Security exceptions follow
  [`security-response.md`](security-response.md) and are disclosed in the
  advisory and decision register.
- Disagreements that cannot be resolved in review are recorded as an
  unresolved question in the RFC or decision register; they are not resolved
  by silently merging an incompatible change.
