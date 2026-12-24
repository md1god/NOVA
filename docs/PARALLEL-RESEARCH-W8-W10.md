# Parallel research briefs — W8, W9, and W10

**Status:** Research synthesis from the universal roadmap and current decision records; no agent protocol, application runtime, hardware backend, or governance process is implemented by this document.
**Snapshot:** 2026-12-25
**Sources reviewed:** docs/ROADMAP-UNIVERSAL.md sections 3.7, 11–12, 14, 16–21; docs/DECISION_REGISTER.md; docs/LANGUAGE-RESEARCH-MATRIX.md; docs/architecture.md; docs/PROOF-ARTIFACTS-001.md.

## W8 — Agent interoperability

### Current design direction

The roadmap calls for an open, provider-neutral, versioned protocol. Shared artifacts include task constraints, source/Core modules, operation passports, dependency locks, plans/patches, tests/diagnostics/benchmarks, receipts/proofs, provenance, and rejected proposals/counterexamples.

Agent roles are workflow permissions, not trust labels. Architect, implementer, compiler, verification, security, performance, documentation, and release roles must have explicit scopes. Agent-generated code remains untrusted until it passes the same checks as human-authored code.

### Minimum protocol contract to design

1. Version negotiation and capability discovery.
2. Canonical schemas and stable artifact identifiers/digests.
3. Task envelope with scope, constraints, acceptance criteria, and permitted actions.
4. Patch envelope with base commit, changed paths, diff, provenance, and test evidence.
5. Structured diagnostics and explicit unsupported/error states.
6. Least-privilege, scoped, expiring credentials; no secrets in prompts or artifacts.
7. Auditable action logs, idempotency/replay handling, and protected-action approval.
8. Independent/adversarial review records, including disagreements and counterexamples.

### Experiments and acceptance gates

- Define a provider-neutral JSON artifact envelope without embedding any vendor-specific prompt format.
- Have two independent adapters exchange the same task, patch, and test-result fixtures.
- Replay a patch against the wrong base commit and require a deterministic rejection.
- Test expired/revoked credentials, out-of-scope writes, duplicate/replayed actions, malformed provenance, and malicious tool output.
- Ensure only repository policy and deterministic checks can accept a patch; agent consensus is not an acceptance signal.

**Current W8 status:** Researching. ADR-0009 is provisional; no interoperable agent protocol implementation is claimed.

## W9 — Application and hardware destination tracks

### Dependency-first scope

The roadmap names web/services, desktop/mobile, games/interactive media, scientific/professional software, embedded systems/OS, and hardware as destination tracks. These are not six independent promises of immediate production delivery: each depends on language semantics, runtime, memory/resource controls, standard library, FFI, backend coverage, and security gates.

### Vertical-slice selection criteria

Choose one small end-to-end slice per destination only after listing:
- required Core types/operations and effects;
- runtime and memory requirements;
- host APIs, FFI, ABI, and packaging;
- backend target and unsupported gaps;
- test harness, deterministic replay, and security boundary;
- measurable user value and a reproducible workload.

Recommended first feasibility slices (not implementation commitments):
- Web: a deterministic pure computation exposed through a minimal WASM/browser host.
- Desktop/mobile: a small CLI/library core reused by one native host, before UI framework design.
- Games: deterministic fixed-step simulation without rendering first; graphics/audio/input remain separate adapters.
- Scientific: reproducible data transformation with explicit units/provenance and independent numeric oracle.
- Embedded: compile a bounded pure graph for an emulator with an explicit memory map; no device I/O until capability/FFI rules exist.
- OS: defer kernel work; first prove freestanding compilation, ABI, startup, memory layout, and emulator test harness.
- Hardware: profile representative workloads and compare existing CPU/GPU/SIMD options before FPGA or custom ISA proposals.

### Acceptance gates

A destination track is not production-ready until its minimal vertical slice passes conformance, resource, failure, packaging, platform, and security tests and has documented maintenance ownership. A demo that only proves code generation is not a complete application runtime.

**Current W9 status:** Researching. These are feasibility candidates; no production destination implementation is claimed.

## W10 — Governance, compatibility, and ecosystem maturity

### Existing policy foundation

The roadmap already requires versioned specifications, conformance suites, multiple independent implementations, release/deprecation/RFC/security-response policies, and open interoperability. The repository also has a decision register that distinguishes accepted, provisional, rejected, deferred, and superseded decisions.

### Governance package to complete

1. RFC lifecycle: proposal, discussion, prototype, acceptance/rejection, implementation, and supersession.
2. ADR requirements for semantic, security, ABI, and ecosystem choices.
3. Compatibility policy across module format, Core semantics, operation versions, frontend syntax, ABI, receipts, proof artifacts, and agent protocol.
4. Release channels and support labels: experimental, preview, stable, deprecated, removed.
5. Security reporting, triage, embargo, patch, disclosure, and dependency response.
6. Contribution standards: tests, conformance vectors, bilingual docs, provenance, licensing, and maintainership.
7. Release checklist: reproducible builds, dependency inventory, security review, migration notes, test evidence, and rollback strategy.
8. Governance safeguards against agent automation loops, uncontrolled writes, privilege escalation, and unreviewed release actions.

### Acceptance gates

Policies must be published, versioned, exercised by actual PR/release workflows, and independently reviewable. A policy document alone does not establish enforcement. Protected changes and releases must be gated by repository configuration and recorded evidence.

**Current W10 status:** Researching. The decision register and roadmap are inputs; the complete governance workflow is not yet demonstrated as enforced.

## Cross-workstream dependency rules

- W8 depends on stable schemas, Core identity, permissions, diagnostics, and evidence labels from W1/W6/W7.
- W9 depends on Core types/control flow, memory/resources, FFI/packages, backends, and W4 security boundaries.
- W10 governs every track but must be enforced by branch protection, CI, release automation, and audit logs rather than prose alone.

These tracks can research concurrently. Production and compatibility claims remain blocked until their explicit prerequisites and exit criteria are met.
