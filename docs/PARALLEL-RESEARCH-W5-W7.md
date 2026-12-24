# Parallel research briefs — W5, W6, and W7

**Status:** Research synthesis from existing repository evidence; no package manager, SDK, LSP, proof checker, or new runtime feature is implemented here.
**Snapshot:** 2026-12-25
**Sources reviewed:** docs/architecture.md, docs/LANGUAGE-RESEARCH-MATRIX.md, docs/PROOF-ARTIFACTS-001.md, docs/explorer-integration.md, src/nova/cli.py, src/nova/obs.py, and the existing support/status manifests.

## W5 — Standard library, packages, and interoperability

### Current evidence and gaps

- The current operation registry is a closed, implementation-owned v0.1 set. The project has not established a general standard library, package manager, package registry, package-signing model, or stable FFI/ABI.
- The architecture and language research matrix identify explicit effects, capabilities, versioned operations, and C/native interoperability as research directions, not completed interfaces.
- Domain operations must not gain ambient authority. Their operation definitions need versioned schemas, effects, capability requirements, errors, determinism, resource bounds, and conformance vectors.
- Existing scientific operations are a domain-specific implemented subset; they do not establish general string, filesystem, network, process, database, or UI libraries.

### Decisions and experiments

1. Define standard-library domain boundaries: numeric/collections, text/bytes, time/randomness, files/network, process/system, concurrency, serialization, and domain packages.
2. Separate language intrinsics from versioned operation packages; specify namespace ownership and collision rules.
3. Define package metadata, semantic versioning, dependency resolution, reproducible lockfiles, provenance, signature/trust roots, revocation, and vulnerability response before implementing a registry.
4. Define FFI contracts for data layout, ownership transfer, errors, effects, capability handoff, ABI versioning, and host callbacks.
5. Prototype one pure numeric package and one capability-gated host package; test cross-version rejection and reproducible dependency resolution.

**Acceptance evidence:** operation schemas and fixtures are generated from a single registry; unknown or revoked packages fail closed; package resolution is reproducible; FFI boundary tests cover ownership, errors, effects, and malformed host data.

**Current W5 status:** Researching only after the package/ABI requirements are documented; no package infrastructure is claimed implemented.

## W6 — SDK, tooling, and developer experience

### Current evidence and gaps

- The repository contains a Python CLI and a browser verifier. The CLI loads JSON or NOVA Text, validates/executes the supported subset, supports interpreter/Python selection and a limited WASM route, and exposes interpreter-only trace/budget controls.
- No complete SDK contract, stable public embedding API, formatter, language server, debugger, profiler, package-aware build system, or editor integration is established by the current source inventory.
- The parser's line-based diagnostics are not yet a complete source-map and machine-readable diagnostic protocol.

### Toolchain map to design

1. CLI contract: stable subcommands, exit codes, JSON diagnostics, version reporting, backend capability discovery, and reproducible invocation.
2. Formatter/linter: syntax-aware formatting, semantic warnings, and no rewriting that changes Core meaning.
3. LSP/editor: source maps, diagnostics, hover/type information, operation schemas, completion, references, and safe code actions.
4. Debugging/profiling: node/region traces, deterministic replay, cost attribution, and explicit backend-specific support.
5. SDK/API: stable module loading, validation, execution, cancellation, capability injection, receipts, and typed errors.
6. Build/test integration: conformance runner, generated fixtures, backend matrix, reproducible artifacts, and CI-friendly machine output.

**Acceptance evidence:** a clean environment can install/use the CLI; stable machine-readable diagnostics have conformance tests; LSP features map to canonical Core/source spans; SDK compatibility is versioned; unsupported tooling features are explicit.

**Current W6 status:** Researching. Existing CLI/browser tools are prototypes, not a complete developer toolchain.

## W7 — Discovery, reproducibility, and proof

### Current evidence and boundaries

- NOVA receipts replay a specific module/input execution and bind recorded outputs; they do not prove the experiment's intent, authorship, truth, or universal correctness.
- Runtime require/ensure contracts are checked for a specific execution; they are not theorem proofs.
- The proof-artifact RFC and JSON envelope schema are design-only. No proof kernel, independent proof checker, proof-carrying compiler pipeline, or machine-checked theorem artifact is implemented.
- Explorer's NOVA-OBS/0.1 and NOVA-OBS-ARCHIVE/0.1 are separate observation-data formats, not executable Core Graph programs. The reader validates archive shape and limits and executes nothing.
- Explorer separates raw observations, derived measurements, hypotheses, analysis, and provenance. The archive does not assign universal meaning to arbitrary numeric vectors.

### Evidence architecture to preserve

Keep these labels distinct and versioned: parsed, validated, tested, contract_checked, reproduced, independently_reproduced, formally_proved, and refinement_checked. Do not collapse them into a generic verified state.

### Experiments and acceptance tests

1. Define a provenance manifest for experiment identity, raw inputs, device/sensor, conditions, model/provider/version, transformations, derived measurements, hypotheses, and limitations.
2. Test that raw observation payloads remain byte/value faithful and that derived data/hypotheses cannot overwrite them.
3. Add archive compatibility, size/depth, duplicate-key, malformed-number, provenance, and tampering tests.
4. Design a minimal independent proof checker only after a precise proposition language and trusted-base boundary exist; test malformed and invalid proofs, not just valid envelopes.
5. Link receipts and proof artifacts by digest only; receipt replay must never be presented as proof acceptance.
6. Define replication protocol, including failed/null results and environment capture, before calling an experiment independently reproduced.

**Current W7 status:** Researching. Existing Explorer archive and proof-RFC artifacts are useful inputs, not implemented proof infrastructure.

## Cross-workstream integration

W5 package and FFI proposals depend on W1 type, operation, effect, error, and ABI decisions. W6 tools depend on stable source maps, diagnostics, and Core schemas. W7 evidence depends on canonical identity, operation versions, and a strict separation of observation data from executable programs. These tracks can research and prototype concurrently, but stable public guarantees remain gated by their upstream contracts.
