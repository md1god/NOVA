# NOVA Language and Compiler Research Matrix

**Status:** Comparative research plan, not a decision to copy or depend on any listed project.  
**Purpose:** extract proven ideas, identify trade-offs, and test whether each idea fits NOVA's semantic Core.

## 1. Evaluation rules

For each candidate, assess:
1. semantic clarity and specification quality;
2. memory safety and resource control;
3. type-system expressiveness and error quality;
4. compiler/runtime maturity and portability;
5. interoperability and ABI;
6. concurrency and determinism;
7. performance on representative workloads;
8. tooling, libraries, debugging, and package ecosystem;
9. verification, testing, and supply-chain story;
10. implementation and long-term maintenance cost.

Do not rank languages with a single score before defining workloads and weights. Separate language design from compiler infrastructure and proof tooling.

## 2. Language and system comparison

| Candidate | Ideas worth studying | Costs / traps to avoid | NOVA research action |
|---|---|---|---|
| C | Stable ABI, explicit layout, systems access, broad interoperability | Undefined behavior, manual lifetime burden, portability traps | Define a narrow C ABI and safe FFI boundary |
| C++ | Zero-cost abstractions, templates, RAII, mature systems/game ecosystem | Complex language surface, build complexity, undefined behavior | Study RAII/ABI and library integration; do not inherit the whole language |
| Rust | Ownership/borrowing, traits, pattern matching, explicit unsafe boundaries, Cargo | Steep learning curve, compile-time complexity, ownership model may constrain some workloads | Prototype ownership and FFI models; borrow concepts, not syntax wholesale |
| Python | Fast prototyping, readable syntax, scientific ecosystem, tooling | Dynamic runtime costs, packaging/environment drift, GIL/runtime constraints for some workloads | Keep as reference/tooling and scientific bridge, not normative semantics |
| Zig | Explicit allocation, comptime, C interoperability, simple build story | Ecosystem and language stability must be evaluated; manual memory responsibility | Study allocator interfaces and compile-time facilities |
| Go | Simple concurrency model, fast tooling, deployment simplicity | GC/runtime trade-offs, limited low-level control in some domains | Study structured concurrency, tooling, and deployment |
| C# / .NET | Strong tooling, managed runtime, async, desktop ecosystem | Runtime dependency and GC trade-offs for low-level targets | Study IDE/debugger integration and managed application target |
| Java / Kotlin | Mature VM, libraries, portability, null-safety improvements | VM/runtime footprint and low-level control trade-offs | Study module systems, managed target and ecosystem bridges |
| Swift | Value semantics, ownership evolution, safe systems APIs, Apple platform integration | Platform and toolchain ecosystem concentration | Study value semantics and native application integration |
| JavaScript / TypeScript | Ubiquitous web deployment, event loop, enormous ecosystem | Dynamic runtime semantics and host-specific behavior | Use as web interop target; define explicit boundary semantics |
| Haskell / OCaml / F# | Algebraic data types, pattern matching, functional abstractions, strong type systems | Learning curve, runtime/interoperability and ecosystem fit vary | Study type design and functional Core representation |
| Koka | Effect typing and effect inference | Research maturity and adoption constraints | Prototype explicit effect rows and compare ergonomics |
| Ada / SPARK | Contracts, static analysis, high-integrity systems | Restrictive subset/tooling and learning overhead | Study proof-oriented systems subset and contracts |
| Dafny / Why3 | Verification conditions and SMT-backed proof workflows | Solver assumptions, proof maintenance, bounded theorem scope | Use as candidates for a verification bridge |
| Lean / Coq / Isabelle | Small trusted kernels and proof objects | Proof engineering cost and integration complexity | Study external proof artifact verification; keep proof kernel separate |
| Julia / R / NumPy | Scientific arrays, numerical workflows, ecosystem | Runtime/packaging differences and floating-point portability | Preserve scientific interop and define numeric contracts |
| Futhark | Data-parallel array semantics and GPU compilation | Specialized programming model | Study portable parallel array subset |
| Halide | Separating algorithm from schedule | Domain-specific scope and extra scheduling model | Study schedule/semantics separation for image and tensor workloads |
| WebAssembly / WASI | Portable binary target, capability-oriented host interfaces | Feature/runtime fragmentation and sandbox limits depend on host | Define a first portable backend and capability ABI |

## 3. Compiler and runtime infrastructure

| Candidate | Strengths to evaluate | Risks / unknowns | Required experiment |
|---|---|---|---|
| LLVM | Mature native optimization, many CPU targets, debug/tooling ecosystem | Large integration surface, compile-time and maintenance complexity | Lower representative Core programs; compare codegen, debug info, compile time |
| MLIR | Multiple abstraction levels, dialects, rewrite infrastructure, heterogeneous lowering | Designing/maintaining dialects and conversion correctness is substantial work | Model NOVA Core and high-level tensor/parallel operations as dialects |
| Cranelift | Smaller native codegen focus, useful JIT/AOT possibilities | Target/optimization coverage differs from LLVM | Prototype CLI/native workloads and compare startup, compile time, code quality |
| Direct code generation | Small trusted surface for a very narrow target | Quickly becomes expensive across ABIs, optimizations, and architectures | Consider only for a tiny bootstrap or embedded target |
| WebAssembly toolchains | Portable deployment and browser integration | Host APIs and WASI profiles differ | Build a reference WASM target after Core semantics stabilize |

No compiler backend is selected by this matrix. Selection requires a shared conformance suite, real NOVA programs, reproducible benchmark methodology, and documented trade-offs.

## 4. Rattle and proof-oriented design

Rattle is a research reference for proof-carrying programs and explicit trusted bases. Treat reports about its capabilities as claims to verify against primary technical documentation and implementation evidence before depending on them.

NOVA should investigate:
- machine-checkable contracts;
- build gates for claims that require proof;
- explicit trusted-base declarations;
- foreign-call contracts marked as assumptions;
- small independent proof checkers;
- provenance linking source, Core, generated code, and proof artifacts.

NOVA should not claim machine-code proof, verified compiler correctness, or a custom proof assistant unless those components are implemented and independently checked.

### Rattle: proof-oriented systems programming (Anthropic, December 2026)

Primary source: [anthropics/rattle](https://github.com/anthropics/rattle). Rattle is a Rust-like, dependently typed research preview paired with AnTT. Its notable design contributions for NOVA to study are:

- Function contracts expressed as `requires` / `ensures` and translated into proof obligations over a defined MIR.
- A small, explicit proof-checking base and a documented trusted-base / threat-model inventory.
- Verified lowering stages whose backends must preserve the semantics of the intermediate representation.
- Proof artifacts and agent skills intended to help AI systems construct and discharge verification obligations.
- Explicit acknowledgement of assumptions at FFI, OS, processor-model, build-cache, and runtime boundaries.

Limits that NOVA must not inherit or conceal: Rattle's public README labels it a research preview that is not maintained and is not accepting contributions; it is not security audited; its surface-language frontend is trusted because source-to-MIR semantics are not yet fully defined; its machine-level claims terminate at a model of x86/Linux whose correspondence to real systems is tested rather than proved; and the project documents known holes. Its current target scope is also narrower than a universal portable runtime.

**NOVA decision:** study the contract/proof pipeline, trusted-base accounting, proof-carrying build artifacts, and verified lowering. Do not copy Rattle's dependent type theory or Rust-like surface syntax wholesale, do not make AnTT a runtime dependency, and do not claim end-to-end machine-code verification. NOVA's first step is to make Core semantics normative and independently checkable; any later proof system must identify exactly which claims it proves and which assumptions remain trusted.

## 5. Proposed NOVA design hypotheses to test

| Hypothesis | Prototype | Acceptance evidence |
|---|---|---|
| One semantic Core can serve multiple authoring syntaxes | Text front end plus structured JSON/agent front end | Same canonical Core and identical conformance outcomes |
| Operation passports reduce ambiguity | Generate schema, docs, and fixtures from one operation definition | No hand-maintained divergence; schema mutation tests |
| Effects and capabilities can be checked independently of syntax | Core-level effect verifier and host grant API | Denial, scope, revocation, and ordering tests |
| Memory safety can coexist with systems access | Compare ownership, region, and explicit allocation prototypes | Lifetime/aliasing tests and FFI examples |
| Backends can preserve observable semantics | Interpreter, native prototype, WASM prototype | Differential conformance and unsupported-feature behavior |
| Agent interoperability can be provider-neutral | Two independent adapters exchange Core and test artifacts | Same artifact accepted and executed by both |
| Verification can remain small and auditable | External proof format plus tiny checker | Negative proof tests and trusted-base inventory |

## 6. Research process

For every adopted idea:
1. identify the original problem and the source design;
2. read primary documentation/specification and implementation where possible;
3. record strengths, weaknesses, and known limitations;
4. create a minimal NOVA prototype;
5. compare ergonomics, semantics, safety, performance, and maintenance;
6. obtain independent review;
7. record accept/reject/defer in the decision register.

A language's popularity is not evidence that its design fits NOVA. A benchmark without equivalent semantics is not a fair comparison.
