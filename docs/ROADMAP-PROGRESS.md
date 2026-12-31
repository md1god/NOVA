# ROADMAP PROGRESS (reconciled)

Generated: 2026-12-31 from `tools/autopilot_tasks.json` against `main` (`45221c49d6a82a46d313bbf996a5cac16a07ab2c`).

## Counts

- complete: 49
- partial: 21
- missing: 58
- no-status-line: 0
- total: 128

This is a record reconciliation based on docs/changes presence and STATUS lines. It is not proof that every historical complete task was re-run in this pass.

## Per-task

| ID | Title | Status | Evidence |
|---|---|---|---|
| S4-3 | replay reproduces the identical Finding | COMPLETE | docs/changes/S4-3.md |
| S1-4 | matrix operations in WASM | PARTIAL | docs/changes/S1-4.md |
| S2-3 | remaining statistics in the browser verifier | COMPLETE | docs/changes/S2-3.md |
| S2-5 | power and MDE calibration and remaining parity | COMPLETE | docs/changes/S2-5.md |
| S2-4 | Explorer structural permutation conformance | COMPLETE | docs/changes/S2-4.md |
| S3-1 | n-gram, frequency, FFT and filters | PARTIAL | docs/changes/S3-1.md |
| S3-2 | capability-gated File.Read and Audio.Read | PARTIAL | docs/changes/S3-2.md |
| S2-1 | value and resource lifetime management | COMPLETE | docs/changes/S2-1.md |
| S0-2 | exact control-flow, memory, error and serialization rules | COMPLETE | docs/changes/S0-2.md |
| S1-3 | units and uncertainty library | COMPLETE | docs/changes/S1-3.md |
| X-3 | typed tensor and stream operations | COMPLETE | docs/changes/X-3.md |
| S4-2 | executable archives, remaining conversion | COMPLETE | docs/changes/S4-2.md |
| S6-1 | machine-readable operation catalog | COMPLETE | docs/changes/S6-1.md |
| U0-1 | Complete content-level review of all source details, specs, tests, workflows,... | COMPLETE | docs/changes/U0-1.md |
| U0-2 | Reconcile README, legacy roadmap, specs, support matrix, threat model, and FINDINGS.md... | COMPLETE | docs/changes/U0-2.md |
| U0-3 | Freeze current v0.1 behavior as a compatibility baseline with a recorded full CI run. | COMPLETE | docs/changes/U0-3.md |
| U0-4 | Define release/version, contribution, RFC, and evidence policies. | COMPLETE | docs/changes/U0-4.md |
| U0-5 | Automate generation of the existing machine-readable feature/status manifest from... | COMPLETE | docs/changes/U0-5.md |
| U1-1 | Specify canonical serialization, IDs, source maps, graph validation, and version... | COMPLETE | docs/changes/U1-1.md |
| U1-2 | Specify control flow, functions, modules, typed errors, memory semantics, and determinism. | COMPLETE | docs/changes/U1-2.md |
| U1-3 | Specify operation passports and generated support matrix. | COMPLETE | docs/changes/U1-3.md |
| U1-4 | Expand conformance corpus, property tests, differential tests, and malformed-input cases. | COMPLETE | docs/changes/U1-4.md |
| U1-5 | Freeze a stable Core v1 contract only after two independent implementations agree. | PARTIAL | docs/changes/U1-5.md |
| U2-1 | Design grammar and language reference. | COMPLETE | docs/changes/U2-1.md |
| U2-2 | Add functions, variables, scopes, modules, imports, data types, structs, enums,... | MISSING | no docs/changes record on main |
| U2-3 | Add runtime control flow and bounded loops. | COMPLETE | docs/changes/U2-3.md |
| U2-4 | Add typed errors, explicit casts, and diagnostics. | PARTIAL | docs/changes/U2-4.md |
| U2-5 | Add formatter, linter, documentation comments, and language server. | COMPLETE | docs/changes/U2-5.md |
| U2-6 | Keep syntax lowering to the existing semantic Core; no second execution model. | COMPLETE | docs/changes/U2-6.md |
| U2-7 | Refinement value types: a named type carries a decidable predicate checked at validation and at ingress. | COMPLETE | docs/changes/U2-7.md |
| U3-1 | Compare ownership/borrowing, regions, reference counting, and tracing GC. | COMPLETE | docs/changes/U3-1.md |
| U3-2 | Specify lifetimes, allocation, layout, aliasing, atomics, and unsafe boundaries. | COMPLETE | docs/changes/U3-2.md |
| U3-3 | Implement typed errors, cancellation, cleanup, and structured concurrency semantics. | MISSING | no docs/changes record on main |
| U3-4 | Generalize capabilities and effects with scope, attenuation, expiry, resource... | MISSING | no docs/changes record on main |
| U3-5 | Add CPU, memory, recursion, file, network, and device budgets. | MISSING | no docs/changes record on main |
| U3-6 | Implement host-enforced sandboxing separately from language validation. | MISSING | no docs/changes record on main |
| U3-7 | Service effects: graphs declare needs, tests and receipts provide deterministic providers. | COMPLETE | docs/changes/U3-7.md |
| U4-1 | Prototype LLVM, MLIR, and Cranelift paths against the same representative workloads. | PARTIAL | docs/changes/U4-1.md |
| U4-2 | Select backend(s) by written decision record. | MISSING | no docs/changes record on main |
| U4-3 | Implement native code generation, linker integration, debug symbols, and source mapping. | MISSING | no docs/changes record on main |
| U4-4 | Build Windows and Linux command-line executables; add macOS/AArch64 when validated. | MISSING | no docs/changes record on main |
| U4-5 | Compare against equivalent C, C++, Rust, and Python programs. | MISSING | no docs/changes record on main |
| U4-6 | Publish reproducible performance and binary-size reports. | MISSING | no docs/changes record on main |
| U5-1 | Implement collections, strings, Unicode, math, time, files, processes, serialization,... | MISSING | no docs/changes record on main |
| U5-2 | Add networking, async, concurrency, database interfaces, and platform APIs. | MISSING | no docs/changes record on main |
| U5-3 | Design package manager, registry, lockfiles, content-addressed storage, and offline cache. | MISSING | no docs/changes record on main |
| U5-4 | Add signatures, SBOM, license metadata, vulnerability advisories, and reproducible builds. | MISSING | no docs/changes record on main |
| U5-5 | Establish library review, maintenance, and deprecation policy. | MISSING | no docs/changes record on main |
| U6-1 | C ABI and C interoperability. | COMPLETE | docs/changes/U6-1.md |
| U6-2 | Rust and C++ bindings with explicit ownership and error contracts. | PARTIAL | docs/changes/U6-2.md |
| U6-3 | Python bindings and scientific-library interoperability. | PARTIAL | docs/changes/U6-3.md |
| U6-4 | JavaScript/TypeScript and WebAssembly bindings. | MISSING | no docs/changes record on main |
| U6-5 | Binding generator and ABI compatibility tests. | MISSING | no docs/changes record on main |
| U7-1 | WASM backend and independent runtime conformance. | PARTIAL | docs/changes/U7-1.md |
| U7-2 | WASI and browser capability profiles. | MISSING | no docs/changes record on main |
| U7-3 | DOM/browser API interop and JavaScript boundary. | MISSING | no docs/changes record on main |
| U7-4 | HTTP, WebSocket, server APIs, and database adapters. | MISSING | no docs/changes record on main |
| U7-5 | Front-end UI and full-stack templates. | MISSING | no docs/changes record on main |
| U7-6 | Deployable sample website and service. | MISSING | no docs/changes record on main |
| U8-1 | Language server, editor integration, formatter, debugger, profiler, and test explorer. | MISSING | no docs/changes record on main |
| U8-2 | Project wizard, package UI, build/run/debug workflows. | MISSING | no docs/changes record on main |
| U8-3 | Core Graph visualizer and source-to-machine inspection. | PARTIAL | docs/changes/U8-3.md |
| U8-4 | Receipt/proof inspector and diagnostic explanations. | MISSING | no docs/changes record on main |
| U8-5 | Accessibility, localization, and cross-platform packaging. | MISSING | no docs/changes record on main |
| U8-6 | Incremental verification: skip re-checking graphs, tests and receipts whose content hashes are unchanged. | COMPLETE | docs/changes/U8-6.md |
| U9-1 | Native UI and platform abstraction research. | COMPLETE | docs/changes/U9-1.md |
| U9-2 | Windows/Linux/macOS application templates. | MISSING | no docs/changes record on main |
| U9-3 | Android/iOS integration after toolchain and ABI validation. | MISSING | no docs/changes record on main |
| U9-4 | Permissions, signing, packaging, updates, and accessibility. | MISSING | no docs/changes record on main |
| U9-5 | Ship one useful cross-platform reference application. | MISSING | no docs/changes record on main |
| U10-1 | Graphics abstraction and rendering backend. | COMPLETE | docs/changes/U10-1.md |
| U10-2 | GPU compute and shader interop. | PARTIAL | docs/changes/U10-2.md |
| U10-3 | Input, windowing, audio, asset pipeline, animation, and scene management. | PARTIAL | docs/changes/U10-3.md |
| U10-4 | Physics, collision, navigation, and deterministic simulation options. | PARTIAL | docs/changes/U10-4.md |
| U10-5 | ECS/data-oriented libraries, multiplayer networking, and profiling. | PARTIAL | docs/changes/U10-5.md |
| U10-6 | Build a small 2D game, then a 3D demonstrator, then a complete racing game. | MISSING | no docs/changes record on main |
| U11-1 | Units, uncertainty, matrices, linear algebra, signal processing, and reproducible... | PARTIAL | docs/changes/U11-1.md |
| U11-2 | Hypothesis, null model, preregistration, data lineage, and immutable experiment schema. | MISSING | no docs/changes record on main |
| U11-3 | Power analysis, leakage checks, replication workflows, and negative-result handling. | MISSING | no docs/changes record on main |
| U11-4 | Independent scientific oracles and cross-language comparison. | MISSING | no docs/changes record on main |
| U11-5 | Explorer archive reader with strict validation and round-trip conformance. | MISSING | no docs/changes record on main |
| U11-6 | Machine-readable evidence ledger and proof/receipt separation. | MISSING | no docs/changes record on main |
| U11-7 | Domain-specific packages for science and engineering. | MISSING | no docs/changes record on main |
| U12-1 | Separate execution receipts from proof artifacts. | COMPLETE | docs/changes/U12-1.md |
| U12-2 | Small independent proof checker. | PARTIAL | docs/changes/U12-2.md |
| U12-3 | Exhaustive finite-range certificates and counterexample certificates. | MISSING | no docs/changes record on main |
| U12-4 | SMT integration for selected contracts, with solver/version provenance. | MISSING | no docs/changes record on main |
| U12-5 | Formal semantics for a stable Core subset. | COMPLETE | docs/changes/U12-5.md |
| U12-6 | Fuzzing, sandbox escape tests, dependency security, and independent audit. | MISSING | no docs/changes record on main |
| U12-7 | Reproducible build and signed release pipeline. | MISSING | no docs/changes record on main |
| U13-1 | Structured concurrency, async, channels, synchronization, and atomics. | COMPLETE | docs/changes/U13-1.md |
| U13-2 | Dependency-aware scheduler and effect-aware ordering. | COMPLETE | docs/changes/U13-2.md |
| U13-3 | CPU parallel execution and race detection. | COMPLETE | docs/changes/U13-3.md |
| U13-4 | GPU and accelerator scheduling. | PARTIAL | docs/changes/U13-4.md |
| U13-5 | Distributed execution and remote workers where semantics permit. | PARTIAL | docs/changes/U13-5.md |
| U13-6 | Determinism and numerical tolerance policy per operation. | COMPLETE | docs/changes/U13-6.md |
| U14-1 | Define open schemas, version negotiation, operation discovery, and agent capability... | COMPLETE | docs/changes/U14-1.md |
| U14-2 | Define artifacts for tasks, source, Core, plans, patches, diagnostics, tests,... | COMPLETE | docs/changes/U14-2.md |
| U14-3 | Build adapters for Claude Code, Gemini, OpenAI/Codex, and local models without vendor... | COMPLETE | docs/changes/U14-3.md |
| U14-4 | Build agent roles, scoped permissions, branch isolation, and auditable handoffs. | COMPLETE | docs/changes/U14-4.md |
| U14-5 | Create independent adversarial review and multi-model disagreement workflows. | COMPLETE | docs/changes/U14-5.md |
| U14-6 | Build agent skills that produce code + tests + evidence, not code alone. | COMPLETE | docs/changes/U14-6.md |
| U14-7 | Benchmark token cost, validity, repair rate, correctness, and task completion against... | COMPLETE | docs/changes/U14-7.md |
| U15-1 | Implement a compiler subset in a systems language. | MISSING | no docs/changes record on main |
| U15-2 | Implement the same subset in NOVA. | MISSING | no docs/changes record on main |
| U15-3 | Build NOVA compiler with the trusted bootstrap compiler. | MISSING | no docs/changes record on main |
| U15-4 | Rebuild the compiler with the newly built compiler. | MISSING | no docs/changes record on main |
| U15-5 | Compare outputs and test across independent environments. | MISSING | no docs/changes record on main |
| U15-6 | Document bootstrap trust, reproducibility, and remaining trusted components. | MISSING | no docs/changes record on main |
| U16-1 | Freestanding target and cross-compiler. | MISSING | no docs/changes record on main |
| U16-2 | Startup, linker scripts, memory layout, interrupts, and device access. | MISSING | no docs/changes record on main |
| U16-3 | Embedded examples and emulator/hardware CI. | MISSING | no docs/changes record on main |
| U16-4 | Kernel prototype, scheduler, memory management, drivers, and filesystem. | MISSING | no docs/changes record on main |
| U16-5 | Userland, networking, security model, and system services. | MISSING | no docs/changes record on main |
| U16-6 | Independent architecture and security review. | MISSING | no docs/changes record on main |
| U17-1 | Analyze real workloads and stable hot operations. | COMPLETE | docs/changes/U17-1.md |
| U17-2 | Propose optional instruction extensions or accelerators. | COMPLETE | docs/changes/U17-2.md |
| U17-3 | Simulate area, power, latency, throughput, and memory. | PARTIAL | docs/changes/U17-3.md |
| U17-4 | Compare with optimized existing hardware. | PARTIAL | docs/changes/U17-4.md |
| U17-5 | Prototype FPGA/accelerator only when evidence justifies cost. | PARTIAL | docs/changes/U17-5.md |
| U17-6 | Maintain portable software fallback. | MISSING | no docs/changes record on main |
| U18-1 | Publish stable language, Core, ABI, package, receipt, proof, and agent protocol... | COMPLETE | docs/changes/U18-1.md |
| U18-2 | Publish conformance suites and reference vectors under open terms. | COMPLETE | docs/changes/U18-2.md |
| U18-3 | Support at least two independent compiler/runtime implementations. | MISSING | no docs/changes record on main |
| U18-4 | Define versioning, deprecation, compatibility, RFC, and security response processes. | COMPLETE | docs/changes/U18-4.md |
| U18-5 | Establish independent implementation and interoperability events. | MISSING | no docs/changes record on main |
| U18-6 | Build a community-maintained library ecosystem and governance model. | MISSING | no docs/changes record on main |
| DOCS | fold change notes into the project documents | MISSING | no docs/changes record on main |
