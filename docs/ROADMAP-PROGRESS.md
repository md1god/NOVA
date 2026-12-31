# NOVA 128-task reconciliation (evidence-based)

Generated: 2026-12-31 from `tools/autopilot_tasks.json` against `main` (`896be1077dd02d96d3fe7d2dd9334491258ab5ec`, PR #506).

This file reconciles **task records** (the 128 IDs in `tools/autopilot_tasks.json`) with repository evidence. It does **not** claim a task is complete unless its change record ends with `STATUS: complete` and the referenced evidence exists. "Missing" means no change/proposal record was found on `main` for that task ID.

## Summary

- Total tasks: 128
- complete: 44
- partial: 6
- no-status-line: 1
- missing: 77
- Complete = 44/128 (34.4%) by STATUS records; remaining 84 are not complete by record.

## Verified merges / anchors (this reconciliation pass)

- PR [#506](https://github.com/md1god/NOVA/pull/506) merged `896be107` (U17-1) — CI green (test 3.10/3.12/3.13, f64 oracle x64/ARM64, audit). Issue #385 comment: https://github.com/md1god/NOVA/issues/385#issuecomment-8249601802
- PR [#515](https://github.com/md1god/NOVA/pull/515) merged U2-7 (refinement identity/null fixes + CI green).
- PR [#517](https://github.com/md1god/NOVA/pull/517) open: browser verifier refinement-domain check (fixes false-failed refined receipt; regression test added). CI was rerun after test alignment; verify before merge.
- Stale/conflicting PRs closed with evidence: #486 (superseded/conflicting), #509 (duplicate of merged #511), #513 (stale docs snapshot that would regress main). Branches deleted for those closed PRs.
- Autopilot dispatch evidence: manual workflow dispatch created run [52931728000](https://github.com/md1god/NOVA/actions/runs/52931728000) (pending/queued by concurrency) behind in-progress run [52924862475](https://github.com/md1god/NOVA/actions/runs/52924862475). The 52924862475 job log shows `Validate Codex CLI subscription auth` completed successfully; the run remained in_progress in `Run the autopilot` (no new log/update observed during this pass). No claim is made that the three configured models were executed successfully end-to-end.
- Local Codex CLI evidence (owner machine, no secrets printed): `codex-cli 0.180.0`, `codex login status` = logged in via ChatGPT, `codex exec --skip-git-repo-check -C %TEMP% -s read-only "Reply with the single word OK."` returned `OK`.

## 128-task record

| ID | Status | Record | Deps | Owns missing on main | Title |
|---|---|---|---|---|---|
| S4-3 | complete | docs/changes/S4-3.md | - |  | replay reproduces the identical Finding |
| S1-4 | partial | docs/changes/S1-4.md | - |  | matrix operations in WASM |
| S2-3 | complete | docs/changes/S2-3.md | - |  | remaining statistics in the browser verifier |
| S2-5 | complete | docs/changes/S2-5.md | - |  | power and MDE calibration and remaining parity |
| S2-4 | missing | - | - | tests/test_explorer_conformance.py | Explorer structural permutation conformance |
| S3-1 | partial | docs/changes/S3-1.md | - |  | n-gram, frequency, FFT and filters |
| S3-2 | partial | docs/changes/S3-2.md | - |  | capability-gated File.Read and Audio.Read |
| S2-1 | partial | docs/changes/S2-1.md | - |  | value and resource lifetime management |
| S0-2 | complete | docs/changes/S0-2.md | - |  | exact control-flow, memory, error and serialization rules |
| S1-3 | complete | docs/changes/S1-3.md | - |  | units and uncertainty library |
| X-3 | partial | docs/changes/X-3.md | - |  | typed tensor and stream operations |
| S4-2 | missing | - | S4-3,X-3 |  | executable archives, remaining conversion |
| S6-1 | complete | docs/changes/S6-1.md | S4-3 |  | machine-readable operation catalog |
| U0-1 | complete | docs/changes/U0-1.md | - |  | Complete content-level review of all source details, specs, tests, workflows,... |
| U0-2 | complete | docs/changes/U0-2.md | - |  | Reconcile README, legacy roadmap, specs, support matrix, threat model, and FINDINGS.md... |
| U0-3 | complete | docs/changes/U0-3.md | U0-1,U0-2 |  | Freeze current v0.1 behavior as a compatibility baseline with a recorded full CI run. |
| U0-4 | complete | docs/changes/U0-4.md | U0-1 |  | Define release/version, contribution, RFC, and evidence policies. |
| U0-5 | complete | docs/changes/U0-5.md | U0-1,U0-3 |  | Automate generation of the existing machine-readable feature/status manifest from... |
| U1-1 | complete | docs/changes/U1-1.md | - |  | Specify canonical serialization, IDs, source maps, graph validation, and version... |
| U1-2 | complete | docs/changes/U1-2.md | - |  | Specify control flow, functions, modules, typed errors, memory semantics, and determinism. |
| U1-3 | complete | docs/changes/U1-3.md | U1-1,U1-2 |  | Specify operation passports and generated support matrix. |
| U1-4 | complete | docs/changes/U1-4.md | U1-1,U1-2,U1-3 |  | Expand conformance corpus, property tests, differential tests, and malformed-input cases. |
| U1-5 | missing | - | U1-1,U1-2,U1-3,U1-4 | docs/CORE-V1-READINESS.md<br>tests/test_core_v1_readiness.py | Freeze a stable Core v1 contract only after two independent implementations agree. |
| U2-1 | complete | docs/changes/U2-1.md | - |  | Design grammar and language reference. |
| U2-2 | missing | - | U2-1 | tests/test_functions_and_modules.py | Add functions, variables, scopes, modules, imports, data types, structs, enums,... |
| U2-3 | complete | docs/changes/U2-3.md | U2-1 |  | Add runtime control flow and bounded loops. |
| U2-4 | missing | - | U2-1 | tests/test_diagnostics_and_casts.py | Add typed errors, explicit casts, and diagnostics. |
| U2-5 | complete | docs/changes/U2-5.md | U2-1 |  | Add formatter, linter, documentation comments, and language server. |
| U2-6 | complete | docs/changes/U2-6.md | - |  | Keep syntax lowering to the existing semantic Core; no second execution model. |
| U2-7 | complete | docs/changes/U2-7.md | - |  | Refinement value types: a named type carries a decidable predicate checked at validation and at ingress. |
| U3-1 | complete | docs/changes/U3-1.md | - |  | Compare ownership/borrowing, regions, reference counting, and tracing GC. |
| U3-2 | complete | docs/changes/U3-2.md | U3-1 |  | Specify lifetimes, allocation, layout, aliasing, atomics, and unsafe boundaries. |
| U3-3 | missing | - | U3-2 | src/nova/runtime.py<br>tests/test_runtime_cleanup.py | Implement typed errors, cancellation, cleanup, and structured concurrency semantics. |
| U3-4 | missing | - | U3-2,U3-3 | src/nova/capabilities.py<br>tests/test_capabilities.py | Generalize capabilities and effects with scope, attenuation, expiry, resource... |
| U3-5 | missing | - | U3-2,U3-3,U3-4 | src/nova/limits.py<br>tests/test_resource_limits.py | Add CPU, memory, recursion, file, network, and device budgets. |
| U3-6 | missing | - | U3-4,U3-5 | src/nova/sandbox.py<br>tools/nova_sandbox.py<br>docs/security/sandbox-boundary.md<br>tests/test_host_sandbox.py | Implement host-enforced sandboxing separately from language validation. |
| U3-7 | complete | docs/changes/U3-7.md | U3-2,U3-3,U3-4 |  | Service effects: graphs declare needs, tests and receipts provide deterministic providers. |
| U4-1 | missing | - | - | tests/test_native_backend_prototypes.py | Prototype LLVM, MLIR, and Cranelift paths against the same representative workloads. |
| U4-2 | missing | - | U4-1 | docs/decisions/native-backend-selection.md | Select backend(s) by written decision record. |
| U4-3 | missing | - | U4-2 | tests/test_native_codegen.py | Implement native code generation, linker integration, debug symbols, and source mapping. |
| U4-4 | missing | - | U4-3 | tools/nova_build.py<br>tests/test_native_packaging.py | Build Windows and Linux command-line executables; add macOS/AArch64 when validated. |
| U4-5 | missing | - | U4-3,U4-4 | tools/compare_native.py<br>tests/test_native_comparisons.py | Compare against equivalent C, C++, Rust, and Python programs. |
| U4-6 | missing | - | U4-5 | benchmarks/NATIVE-RESULTS.md | Publish reproducible performance and binary-size reports. |
| U5-1 | missing | - | - |  | Implement collections, strings, Unicode, math, time, files, processes, serialization,... |
| U5-2 | missing | - | - | src/nova/network.py<br>src/nova/async_runtime.py<br>src/nova/database.py<br>tests/test_stdlib_services.py | Add networking, async, concurrency, database interfaces, and platform APIs. |
| U5-3 | missing | - | U5-1 | src/nova/packages.py<br>tools/nova_pkg.py<br>tests/test_package_manager.py | Design package manager, registry, lockfiles, content-addressed storage, and offline cache. |
| U5-4 | missing | - | U5-3 | src/nova/supply_chain.py<br>tools/nova_sbom.py<br>tests/test_supply_chain.py | Add signatures, SBOM, license metadata, vulnerability advisories, and reproducible builds. |
| U5-5 | missing | - | U5-3,U5-4 | docs/policies/library-governance.md | Establish library review, maintenance, and deprecation policy. |
| U6-1 | complete | docs/changes/U6-1.md | - |  | C ABI and C interoperability. |
| U6-2 | missing | - | U6-1 | src/nova/ffi/rust.py<br>src/nova/ffi/cpp.py<br>tests/test_ffi_rust_cpp.py | Rust and C++ bindings with explicit ownership and error contracts. |
| U6-3 | missing | - | U6-1 | src/nova/ffi/python.py<br>tests/test_ffi_python.py | Python bindings and scientific-library interoperability. |
| U6-4 | missing | - | U6-1 | src/nova/ffi/javascript.py<br>web/interop.js<br>tests/test_ffi_javascript.py | JavaScript/TypeScript and WebAssembly bindings. |
| U6-5 | missing | - | U6-2,U6-3,U6-4 | src/nova/ffi/codegen.py<br>tools/nova_ffi.py<br>tests/test_ffi_codegen.py | Binding generator and ABI compatibility tests. |
| U7-1 | missing | - | - |  | WASM backend and independent runtime conformance. |
| U7-2 | missing | - | U7-1 | src/nova/wasi.py<br>src/nova/capabilities.py<br>tests/test_wasi_profiles.py | WASI and browser capability profiles. |
| U7-3 | missing | - | U7-1,U7-2 | web/interop.js<br>web/nova.js<br>tests/test_browser_interop.py | DOM/browser API interop and JavaScript boundary. |
| U7-4 | missing | - | U7-1,U7-2 | src/nova/network.py<br>src/nova/webserver.py<br>src/nova/database.py<br>tests/test_network_adapters.py | HTTP, WebSocket, server APIs, and database adapters. |
| U7-5 | missing | - | U7-3,U7-4 | tools/nova_new.py<br>tests/test_web_templates.py | Front-end UI and full-stack templates. |
| U7-6 | missing | - | U7-5 | tests/test_web_service.py | Deployable sample website and service. |
| U8-1 | missing | - | - | src/nova/debugger.py<br>src/nova/profiler.py<br>tests/test_developer_tools.py | Language server, editor integration, formatter, debugger, profiler, and test explorer. |
| U8-2 | missing | - | U8-1 | tools/nova_new.py<br>tools/nova_project.py<br>tests/test_project_wizard.py | Project wizard, package UI, build/run/debug workflows. |
| U8-3 | missing | - | U8-1,U8-2 | web/graph-viewer.js<br>web/graph-viewer.css<br>src/nova/graph_view.py<br>tests/test_graph_visualizer.py | Core Graph visualizer and source-to-machine inspection. |
| U8-4 | missing | - | U8-1,U8-2 | src/nova/proof.py<br>web/evidence-viewer.js<br>tests/test_evidence_viewer.py | Receipt/proof inspector and diagnostic explanations. |
| U8-5 | missing | - | U8-2,U8-3,U8-4 | src/nova/localization.py<br>docs/policies/accessibility.md<br>tests/test_localization.py | Accessibility, localization, and cross-platform packaging. |
| U8-6 | complete | docs/changes/U8-6.md | - |  | Incremental verification: skip re-checking graphs, tests and receipts whose content hashes are unchanged. |
| U9-1 | complete | docs/changes/U9-1.md | - |  | Native UI and platform abstraction research. |
| U9-2 | missing | - | U9-1 | tests/test_desktop_templates.py | Windows/Linux/macOS application templates. |
| U9-3 | missing | - | U9-1 | src/nova/mobile.py<br>tests/test_mobile_toolchain.py | Android/iOS integration after toolchain and ABI validation. |
| U9-4 | missing | - | U9-2,U9-3 | src/nova/deployment.py<br>tools/nova_sign.py<br>tests/test_deployment.py | Permissions, signing, packaging, updates, and accessibility. |
| U9-5 | missing | - | U9-1,U9-2,U9-3,U9-4 | tests/test_reference_app.py | Ship one useful cross-platform reference application. |
| U10-1 | complete | docs/changes/U10-1.md | - |  | Graphics abstraction and rendering backend. |
| U10-2 | missing | - | U10-1 | src/nova/gpu.py<br>src/nova/shaders.py<br>tests/test_gpu_interop.py | GPU compute and shader interop. |
| U10-3 | missing | - | U10-1 | tests/test_media_runtime.py | Input, windowing, audio, asset pipeline, animation, and scene management. |
| U10-4 | missing | - | U10-1 | src/nova/physics.py<br>tests/test_physics.py | Physics, collision, navigation, and deterministic simulation options. |
| U10-5 | missing | - | U10-1 | src/nova/ecs.py<br>src/nova/multiplayer.py<br>tests/test_ecs_multiplayer.py | ECS/data-oriented libraries, multiplayer networking, and profiling. |
| U10-6 | missing | - | U10-2,U10-3,U10-4,U10-5 | tests/test_game_examples.py | Build a small 2D game, then a 3D demonstrator, then a complete racing game. |
| U11-1 | no-status-line | docs/changes/U11-1.md | - |  | Units, uncertainty, matrices, linear algebra, signal processing, and reproducible... |
| U11-2 | missing | - | U11-1 | tests/test_experiment_schema.py | Hypothesis, null model, preregistration, data lineage, and immutable experiment schema. |
| U11-3 | missing | - | U11-1,U11-2 | tools/nova_power.py<br>tests/test_power_analysis.py | Power analysis, leakage checks, replication workflows, and negative-result handling. |
| U11-4 | missing | - | U11-1 | tests/test_scientific_oracles.py<br>tools/scientific_oracles.py | Independent scientific oracles and cross-language comparison. |
| U11-5 | missing | - | U11-2 | tests/test_explorer_archive_reader.py | Explorer archive reader with strict validation and round-trip conformance. |
| U11-6 | missing | - | U11-4,U11-5 | src/nova/evidence.py<br>tests/test_evidence_ledger.py | Machine-readable evidence ledger and proof/receipt separation. |
| U11-7 | missing | - | U11-1,U11-3,U11-6 | tests/test_domain_packages.py | Domain-specific packages for science and engineering. |
| U12-1 | complete | docs/changes/U12-1.md | - | src/nova/proof.py<br>tests/test_receipt_proof_separation.py | Separate execution receipts from proof artifacts. |
| U12-2 | partial | docs/changes/U12-2.md | U12-1 | src/nova/proof.py | Small independent proof checker. |
| U12-3 | missing | - | U12-2 | src/nova/certificates.py<br>tests/test_certificates.py | Exhaustive finite-range certificates and counterexample certificates. |
| U12-4 | missing | - | U12-2 | src/nova/smt.py<br>tests/test_smt.py | SMT integration for selected contracts, with solver/version provenance. |
| U12-5 | complete | docs/changes/U12-5.md | U12-1 |  | Formal semantics for a stable Core subset. |
| U12-6 | missing | - | U12-2,U12-3,U12-4,U12-5 | src/nova/sandbox.py<br>tools/security_audit.py | Fuzzing, sandbox escape tests, dependency security, and independent audit. |
| U12-7 | missing | - | U12-6 | tools/nova_release.py<br>src/nova/supply_chain.py<br>tests/test_reproducible_release.py | Reproducible build and signed release pipeline. |
| U13-1 | complete | docs/changes/U13-1.md | - |  | Structured concurrency, async, channels, synchronization, and atomics. |
| U13-2 | complete | docs/changes/U13-2.md | U13-1 |  | Dependency-aware scheduler and effect-aware ordering. |
| U13-3 | complete | docs/changes/U13-3.md | U13-2,U13-6 |  | CPU parallel execution and race detection. |
| U13-4 | missing | - | U13-2,U13-6 | src/nova/gpu_scheduler.py<br>tests/test_gpu_scheduler.py | GPU and accelerator scheduling. |
| U13-5 | missing | - | U13-2,U13-6 | src/nova/distributed.py<br>tests/test_distributed_runtime.py | Distributed execution and remote workers where semantics permit. |
| U13-6 | complete | docs/changes/U13-6.md | U13-1,U13-2 |  | Determinism and numerical tolerance policy per operation. |
| U14-1 | complete | docs/changes/U14-1.md | - |  | Define open schemas, version negotiation, operation discovery, and agent capability... |
| U14-2 | complete | docs/changes/U14-2.md | U14-1 |  | Define artifacts for tasks, source, Core, plans, patches, diagnostics, tests,... |
| U14-3 | complete | docs/changes/U14-3.md | U14-1 |  | Build adapters for Claude Code, Gemini, OpenAI/Codex, and local models without vendor... |
| U14-4 | complete | docs/changes/U14-4.md | U14-1,U14-2 | src/nova/agents/permissions.py<br>tests/test_agent_permissions.py | Build agent roles, scoped permissions, branch isolation, and auditable handoffs. |
| U14-5 | complete | docs/changes/U14-5.md | U14-4 | src/nova/agents/review.py | Create independent adversarial review and multi-model disagreement workflows. |
| U14-6 | complete | docs/changes/U14-6.md | U14-2,U14-5 |  | Build agent skills that produce code + tests + evidence, not code alone. |
| U14-7 | complete | docs/changes/U14-7.md | U14-2,U14-3,U14-4,U14-5,U14-6 |  | Benchmark token cost, validity, repair rate, correctness, and task completion against... |
| U15-1 | missing | - | - | tests/test_bootstrap_stage1.py | Implement a compiler subset in a systems language. |
| U15-2 | missing | - | - | tests/test_bootstrap_stage2.py | Implement the same subset in NOVA. |
| U15-3 | missing | - | U15-1,U15-2 | tools/nova_bootstrap.py<br>tests/test_bootstrap_builder.py | Build NOVA compiler with the trusted bootstrap compiler. |
| U15-4 | missing | - | U15-3 | tools/nova_bootstrap.py<br>tests/test_bootstrap_rebuild.py | Rebuild the compiler with the newly built compiler. |
| U15-5 | missing | - | U15-4 | tests/test_bootstrap_reproducibility.py | Compare outputs and test across independent environments. |
| U15-6 | missing | - | U15-5 | docs/BOOTSTRAP-TRUST.md | Document bootstrap trust, reproducibility, and remaining trusted components. |
| U16-1 | missing | - | - | src/nova/targets/freestanding.py<br>tests/test_freestanding_target.py | Freestanding target and cross-compiler. |
| U16-2 | missing | - | U16-1 | src/nova/targets/interrupts.py<br>tests/test_embedded_layout.py | Startup, linker scripts, memory layout, interrupts, and device access. |
| U16-3 | missing | - | U16-2 | tests/test_embedded_emulator.py | Embedded examples and emulator/hardware CI. |
| U16-4 | missing | - | U16-2,U16-3 | tests/test_kernel_prototype.py | Kernel prototype, scheduler, memory management, drivers, and filesystem. |
| U16-5 | missing | - | U16-4 | tests/test_kernel_userland.py | Userland, networking, security model, and system services. |
| U16-6 | missing | - | U16-5 | docs/security/embedded-review.md<br>tests/test_embedded_security.py | Independent architecture and security review. |
| U17-1 | complete | docs/changes/U17-1.md | - |  | Analyze real workloads and stable hot operations. |
| U17-2 | missing | - | U17-1 | docs/hardware/instruction-proposals.md<br>src/nova/hardware.py<br>tests/test_hardware_extensions.py | Propose optional instruction extensions or accelerators. |
| U17-3 | missing | - | U17-2 | tools/hardware_model.py<br>tests/test_hardware_model.py | Simulate area, power, latency, throughput, and memory. |
| U17-4 | missing | - | U17-3 | tests/test_hardware_comparison.py | Compare with optimized existing hardware. |
| U17-5 | missing | - | U17-4 | tests/test_fpga_prototype.py | Prototype FPGA/accelerator only when evidence justifies cost. |
| U17-6 | missing | - | U17-4 | src/nova/hardware_fallback.py<br>tests/test_hardware_fallback.py | Maintain portable software fallback. |
| U18-1 | complete | docs/changes/U18-1.md | - |  | Publish stable language, Core, ABI, package, receipt, proof, and agent protocol... |
| U18-2 | complete | docs/changes/U18-2.md | U18-1 |  | Publish conformance suites and reference vectors under open terms. |
| U18-3 | missing | - | U18-1 | tests/test_independent_implementations.py | Support at least two independent compiler/runtime implementations. |
| U18-4 | complete | docs/changes/U18-4.md | U18-1 |  | Define versioning, deprecation, compatibility, RFC, and security response processes. |
| U18-5 | missing | - | U18-2,U18-3 | docs/standards/interoperability.md<br>tests/test_interoperability_protocol.py | Establish independent implementation and interoperability events. |
| U18-6 | missing | - | U18-4,U18-5 | docs/standards/community-ecosystem.md | Build a community-maintained library ecosystem and governance model. |
| DOCS | missing | - | - |  | fold change notes into the project documents |

## Notes / blockers (record-level)

- `S1-4,S2-1,S3-1,S3-2,X-3,U12-2` are partial by their change records.
- `U11-1` has a change record but no `STATUS:` line (record defect); content indicates partial.
- Many missing tasks also have missing owned files (expected until implemented). Some complete tasks list owns paths that do not exist by that exact name (record/path drift) — see rows with "Owns missing on main"; these need manual evidence review before claiming full verification.
- External/human blockers remain for some tracks (independent second implementation/review, hardware/FPGA targets, real provider/model runtime capacity, marketplace/community governance). Do not mark such items complete without evidence.
- This reconciliation does not run CI per historical task; it reconciles records/files present on main. CI evidence is cited only where directly observed in this pass.
