# Native backend selection (U4-2)

Date: 2026-12-31
Status: provisional decision (recorded)

## Context
- U4-1 delivered only a probe/descriptor slice (no real LLVM/MLIR/Cranelift codegen or benchmark results).
- NOVA requires deterministic semantics, auditable lowering, and reproducible evidence.
- Current executable reference path is Python/bytecode/WASM slices; no native backend is production-ready.

## Options considered
1. **Cranelift-first** (Rust ecosystem, fast compile, simpler codegen API)
2. **LLVM-first** (mature optimization/tooling, wider targets, heavier dependency)
3. **MLIR-first** (good multi-level IR, higher integration cost)
4. **Dual-path (Cranelift dev + LLVM release)** (flexibility, higher maintenance)

## Decision (provisional)
- **Primary prototype path:** Cranelift (for fast iteration on a minimal native backend).
- **Secondary evaluation path:** LLVM (for optimization/target breadth comparison).
- **MLIR:** defer until IR/lowering requirements justify the extra complexity.

## Rationale
- Cranelift offers lower integration overhead for an initial native codegen prototype.
- LLVM remains required comparison target for optimization/binary-size baselines.
- No backend is selected as "production" until U4-3+ evidence exists.

## Exit criteria to make decision final
- Same IR subset compiled through Cranelift and LLVM prototypes.
- Reproducible benchmark/binary-size report (U4-5/U4-6).
- Determinism/conformance equivalence against reference semantics.
- Written update replacing this provisional status.

## Consequences
- U4-3 may start with Cranelift bring-up while keeping LLVM comparison harness.
- No claim of selected production backend yet.
