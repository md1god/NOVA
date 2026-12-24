# Parallel research briefs — W2, W3, and W4

**Status:** Evidence-based research briefs; no new runtime feature is implemented by these documents.
**Snapshot:** 2026-12-25
**Sources reviewed:** src/nova/text.py, src/nova/pybackend.py, src/nova/wasm.py, src/nova/cli.py, docs/support-matrix.md, docs/TYPE-OPERATION-MATRIX.md, and docs/THREAT_MODEL.md.

## W2 — Language and frontend research brief

### Observed implementation

- NOVA Text v0.1 is a line-oriented parser that lowers to the existing Core Graph JSON; it is not an independent semantic runtime.
- The parser supports module/graph declarations, inputs, constants, operation calls, outputs, capability declarations and bindings, require/ensure, and experimental conditional-region attributes.
- Its repeat block is a compile-time expansion macro, not a runtime loop. Current guards include nesting depth 4, at most 250,000 expanded lines, and a separate 1,000,000-work-unit scan/expansion cap.
- Parser diagnostics include source line numbers, but there is no stable source-map/diagnostic interchange contract for macro expansion, nested graphs, and downstream backends.
- Parsing and semantic validation are deliberately separate: the parser produces a graph and validate_module remains responsible for semantic legality.

### Requirements before extending the syntax

1. Preserve a single semantic Core. Any new frontend (text, structured JSON, agent-authored format, or future visual editor) must lower to the same versioned Core contract.
2. Specify source spans and provenance for every emitted node, including macro-generated nodes and nodes in referenced region graphs.
3. Define grammar and lexical rules explicitly: whitespace, comments, escapes, string/byte literals, numeric literal forms, Unicode identifiers policy, reserved words, and error recovery.
4. Decide whether the authoring language is intentionally minimal or intended to grow into a general-purpose language. Additional syntax sugar alone does not establish general-purpose status.
5. Keep compile-time repetition distinct from runtime iteration; never silently change repeat into a runtime construct.
6. Make diagnostics machine-readable with stable codes while keeping human messages localizable.

### Prototype experiments and acceptance tests

- Compare a minimal line-oriented grammar, a structured JSON authoring profile, and a richer block/region syntax using the same small programs.
- Include duplicate declarations, unknown operations, malformed references, nested region references, macro shadowing, boundary-size expansions, Unicode and invalid numeric literals.
- Verify that each frontend produces semantically identical Core for equivalent programs and that source locations map back to original source.
- Require deterministic parsing and stable diagnostics across repeated runs.

**Current W2 status:** Researching. No new parser implementation or syntax is accepted by this brief.

## W3 — Compiler and backend parity research brief

### Observed executor roles and limitations

| Executor | Current role | Important limits / coupling |
|---|---|---|
| Validator + reference interpreter | Reference v0.1 semantics | Optional execution Budget is interpreter-only; not an OS sandbox. |
| Python backend | Experimental source-lowering/conformance path | Shares validator, numeric helpers, and i64 helper code with the reference path; does not enforce interpreter Budget or node tracing. |
| Browser verifier | Separately implemented verifier | Intentionally narrower; unsupported operations must remain unsupported, not pass. Has fixed replay caps for loops/conditional regions. |
| WASM backend | Experimental binary lowering with a hand-written encoder, run through Node | bool/i32/i64 subset; lazy pure conditional regions for supported scalar types; rejects f64, arrays, capabilities/effects and other unsupported cases. Not a sandbox. |

The current support matrix and type/operation matrix remain authoritative for exact feature-level support. A backend count or shared test result is not proof of independent implementation when semantic helpers are shared.

### Parity model to establish

For each operation/type/control construct, record:
- normative semantic version and source of its contract;
- validator acceptance/rejection;
- interpreter behavior;
- Python backend behavior and shared implementation dependencies;
- browser verifier behavior;
- WASM behavior;
- conformance fixture IDs, positive/negative/boundary/adversarial coverage;
- resource and capability behavior;
- explicit unsupported behavior.

A backend may claim support only for the exact tested subset. If it cannot preserve semantics, it must reject at validation/compile time or report unsupported; it must not approximate silently.

### Experiments and gates

1. Generate a machine-readable backend capability manifest from one source of truth rather than maintaining parallel hand-written tables.
2. Build differential runners for identical inputs and compare values, errors, contract verdicts, selected-branch behavior, and receipt outcomes.
3. Add adversarial cases for unsupported fields, types, effects, malformed region references, resource limits, and integer/float boundaries.
4. Measure implementation independence explicitly: shared validator/helpers, runtime, host, and test authorship belong in the trusted-base record.
5. Prototype a second implementation in a different language only after the normative Core contract and vectors are sufficiently stable.

**Current W3 status:** Researching. Existing v0.1 parity evidence is limited to the recorded conformance corpus; this brief does not claim complete backend parity.

## W4 — Runtime, memory, and security research brief

### Current security facts

- NOVA is not audited and is not a production sandbox.
- Validation Limits constrain selected input/graph dimensions; the reference interpreter's optional Budget constrains selected node/work/cell accounting only in that interpreter.
- Python backend and browser verifier do not enforce the same caller-supplied Budget. Browser loop and region replay caps are implementation-specific guardrails.
- No common wall-clock, CPU-time, runtime-memory, or OS-enforced isolation contract exists.
- Capability declarations request authority; they do not grant it. The current effect model is narrow and does not provide a complete capability lifecycle or a general host security boundary.
- Memory allocation, ownership, aliasing, borrowing, and lifetime are not implemented as a general language memory model.

### Threat-analysis work required

Model at least these assets and threat actors:
- host secrets, filesystem/network/process authority, user data, integrity of results/receipts, availability of the host, and integrity of the verifier;
- malicious or malformed modules, compromised operation packages, confused-deputy callers, hostile resource inputs, compromised dependencies, and stale verifier copies.

For every boundary, record the attacker capability, trusted component, enforceable control, residual risk, and a falsifiable test. Separate:
1. parser/validator denial-of-service resistance;
2. runtime resource exhaustion;
3. capability authorization and revocation;
4. memory safety and cross-module isolation;
5. host process/container/OS isolation;
6. supply-chain and package trust;
7. verifier/receipt integrity.

### Architecture experiments

- Evaluate execution in a separate restricted process/container/OS sandbox rather than treating language validation as isolation.
- Define host-enforced CPU, wall-clock, memory, file, network, process, and output limits; test that limits are enforced even when NOVA code is malicious.
- Compare ownership/borrowing, region/arena allocation, reference counting, tracing GC, and explicit allocation against representative graph, numeric, FFI, and systems workloads.
- Define capability scope, expiry, revocation, delegation, audit events, and effect ordering before broadening effectful operations.
- Test cleanup and partial-effect behavior on success, error, cancellation, timeout, and host termination.
- Keep the trusted base small and record shared dependencies between implementations.

**Current W4 status:** Researching. The existing threat model is an honest v0.1 inventory, not a security audit or isolation guarantee.

## Cross-workstream integration rule

W2 syntax, W3 backend experiments, and W4 runtime experiments may proceed concurrently, but none may establish canonical semantics independently. Their proposals feed W1 decisions C1–C14. Any implementation must update Arabic and English documentation, feature/support status, FINDINGS, and tests in the same change where applicable.
