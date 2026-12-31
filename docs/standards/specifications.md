# NOVA public specifications (v0.1)

**Document status:** public specification index and compatibility contract,
published 2026-12-31. It tells an independent implementer which versioned
formats and rules exist, where their normative text lives, and which parts are
draft or partial. It does not promote a draft to a frozen standard and does not
claim that every roadmap item is implemented. Publication is not a claim
that every listed contract is implemented or frozen.

Normative keywords **MUST**, **MUST NOT**, **SHOULD**, and **MAY** describe the
requirements of a published contract at the maturity level recorded below.
Where an implementation and this index disagree, the versioned source document
and the executable tests listed with it are authoritative; an implementation
MUST reject or report `unsupported` rather than silently change semantics.

## 1. Contract inventory and maturity

| Area | Versioned contract | Normative source | Maturity |
|---|---|---|---|
| NOVA Text language | NOVA Text v0.1 grammar/lowering | `docs/NOVA-LANGUAGE.md` | Draft; parser accepts a bounded subset (module, const, input, node, out, loop, region forms documented there). |
| Core Graph | `nova.graph/0.1` | `spec/NOVA-IR-v0.1.md` | Draft for discussion; not frozen. Straight-line typed DAG plus partial bounded scalar loop-fold. |
| Operation registry | `nova.operation-catalog/0.1`, `nova.operation-passports/0.1` | `docs/operation-passports.json`, `tools/generate_support_matrix.py` | Versioned registry snapshot generated from live registries; unsupported backends fail closed. |
| C ABI | ABI 0.1 scalar slice | `docs/spec/c-abi-0.1.md` | Partial stable slice (five checked scalar entry points); not a complete Core Graph ABI. |
| Executable/archive bridge | `nova.archive-execution/0.1`, `NOVA-OBS-ARCHIVE/0.1` | `docs/spec/executable-archive-contract.md` | Partial runtime bridge; explicit caller-directed bindings only. |
| Typed tensor/stream data | `nova.tensor-descriptor/0.1` | `docs/spec/typed-stream-tensor-contract.md` | Draft contract plus partial data-boundary validation; no Core tensor operation. |
| Matrix operations | `core.f64m.transpose`, `core.f64m.matmul` v1 | `docs/spec/matrix-contract.md` | Partial runtime slice: Python/browser supported; WASM transpose only. |
| Execution receipts | `nova.receipt/0.1`, `nova.receipt/0.2`, `nova.receipt/0.3`, `nova.signed-receipt/0.1` | `src/nova/receipt.py` | Versioned and backward-compatible; v0.1/v0.2 remain valid without capabilities. Signatures are HMAC-SHA256 host keys, not identity proofs. |
| Proof artifacts | `nova.proof-artifact/0.1`, `nova.proof-artifact-report/0.1` | `docs/spec/proof-artifact-envelope-0.1.md`, `src/nova/proof_artifact.py` | Envelope/payload-digest integrity only; formal status remains incomplete unless a separate independent proof checker accepts the exact proposition. |
| Agent protocol | `nova.agent-envelope/0.1`, `nova.agent-operation-discovery/0.1`, `nova.agent-capabilities/0.1` | `docs/spec/agent-protocol-0.1.md`, `schemas/agent/` | Partial foundation: schema validation, version negotiation and discovery; no transport, authentication, or remote execution. |
| Package manifest and lockfile | `nova.package-manifest/0.1`, `nova.package-lock/0.1` | This document, section 5 | Published contract; implementation gap recorded in section 6. |

### Additional subsystem contracts

The following design/contract slices are public but explicitly partial or draft;
their implementation boundaries are normative and must not be overclaimed:

| Subsystem | Contract document | Current boundary |
|---|---|---|
| Collections and text | `docs/spec/s1-4-collections-text-contract.md` | Matrix/bounded collections slice; not a general collection generics system. |
| Signal processing | `docs/spec/s3-1-fft-filter-ngram-contract.md` | Partial n-gram/frequency/FFT/filter contract; cross-backend gaps remain where documented. |
| File/Audio capabilities | `docs/spec/s3-2-file-audio-capability-contract.md` | Bounded File.Read slice is implemented; Audio.Read and full C8 lifecycle are blocked. |
| Archive/stream bridge | `docs/spec/s4-2-stream-operator-design.md` | Caller-directed archive bridge; no automatic graph inference. |
| Scientific numerics | `docs/spec/scientific-numerics-u11-1.md` | Bounded scientific numeric rules and limits; not a complete statistics system. |

Formats not listed in this table are not public NOVA v0.1 contracts. New
formats MUST use a new identifier string; existing fields MUST NOT be redefined
in place.

## 2. Versioning and compatibility rules

1. Format identifiers are `nova.<family>/<major>.<minor>` (or the historical
   `nova.<family>/<major>` spelling used by `nova.receipt/0.1`-`0.3`). A change
   that alters interpreting required fields MUST increment the major or publish
   a new format identifier; existing receipt or hash bytes MUST NOT be changed
   in place.
2. Minor additions MUST be optional and ignored only where the contract
   explicitly permits open extension. The current receipt, proof, tensor and
   agent contracts mostly use closed field sets: unknown fields are rejected.
3. A backend that cannot reproduce a contract's semantics MUST report
   `unsupported` or reject the input. It MUST NOT approximate silently.
4. Numeric behavior MUST follow the declared contract, including finite-only
   `f64` rules, exact matrix accumulation (`docs/spec/matrix-contract.md`), and
   explicit conversion rules.
5. Digests are SHA-256 over canonical JSON or declared canonical bytes unless a
   contract states otherwise. A digest proves integrity of bytes under the
   hash, not authorship, truth, or formal correctness.

## 3. Language and Core Graph publication

- NOVA Text source is parsed into a `nova.graph/0.1` module by
  `src/nova/text.py`; semantic checks remain in `validate_module`.
- A `nova.graph/0.1` module MUST declare a supported format version, unique
  graph/node identifiers, declared inputs/constants before use, typed output
  bindings, and explicit operations from the versioned registry.
- Unknown operations, unsupported types, cycles, invalid shapes, unsupported
  capabilities, malformed limits, and malformed JSON MUST fail closed.
- Reference behavior is defined by the validator/reference interpreter and
  differential tests; property and conformance suites are bounded evidence, not
  proof of universal correctness.

## 4. Receipts, proof artifacts, and evidence separation

- Execution receipts (`src/nova/receipt.py`) replay a selected graph with
  recorded inputs and compare results on the named interpreter/Python backends.
  Effectful v0.3 receipts record declared `trustedBase` and explicit
  assumptions; host effect outcomes are not re-verified.
- Proof artifacts (`src/nova/proof_artifact.py`) are a separate envelope with
  claim category, subject references, assumptions and payload digests. A proof
  artifact report MUST report structural/digest integrity; it MUST NOT claim a
  theorem is proved unless an independent designated checker validates the
  proposition and proof object.
- The envelope validator is not a proof checker; it checks structure and
  payload digests only.
- A receipt never gains proof fields, and a proof artifact does not replace
  receipt replay. Formal proof and receipt reproduction are distinct evidence
  classes in `docs/DECISION_REGISTER.md`.

## 5. Package manifest and lockfile contract (v0.1)

This is the published versioned package contract for future package tooling.
It is intentionally smaller than the package-manager roadmap item (U5-3).

A **package manifest** (`nova.package-manifest/0.1`) is a JSON object with:

- `format`: exactly `nova.package-manifest/0.1`;
- `name`: bounded lowercase package identifier;
- `version`: semantic version `major.minor.patch` with optional pre-release
  suffix, no build metadata ambiguity;
- `nova`: required Core/language compatibility range expressed as an explicit
  minimum/maximum version pair;
- `dependencies`: list of objects `{name, version, source}` where `source` is
  `registry` or `git` and carries a pinned digest when resolved;
- `contentDigest`: SHA-256 over canonical declared package content;
- no unknown top-level fields.

A **lockfile** (`nova.package-lock/0.1`) is a JSON object with:

- `format`: exactly `nova.package-lock/0.1`;
- `root`: the root manifest digest;
- `packages`: dependency closure entries with `name`, resolved exact `version`,
  `source`, `digest`, and declared dependency edges;
- deterministic ordering by `(name, version, source)`;
- no unknown top-level fields.

Resolution MUST fail closed on missing digests, duplicate package identities,
version conflicts, digest mismatch, or offline-cache absence. No package
tooling or registry exists yet; this section fixes names and fields only so an
implementation cannot silently invent incompatible names.

## 6. Known implementation gaps (not hidden by this publication)

- Core Graph v0.1 is draft/not frozen; general control flow and a frozen Core
  v1 contract remain future work.
- C ABI coverage is limited to the scalar slice in `docs/spec/c-abi-0.1.md`;
  Windows/macOS export behavior and complete Core/value ABI are unverified.
- Package manifest/lockfile validation and package tooling are not implemented;
  U5-3 owns that work.
- Proof checking is tracked separately (U12-2+); the proof-artifact envelope
  alone does not prove a proposition.
- Agent protocol has no transport, authentication, replay protection, or remote
  execution.
- Archive/tensor/matrix contracts remain partial as stated in their source
  documents; unsupported backends must reject rather than approximate.

## 7. Conformance and change control

A change to a published contract MUST include: a versioned specification
update, tests that demonstrate the changed acceptance/rejection behavior, and
an updated migration note when existing bytes are affected. Independent
implementations are expected to validate against the public conformance suites
and compatibility baseline; passing a finite suite is evidence for those cases
only.

