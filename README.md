# NOVA
### Native Objective Virtual Architecture

**[العربية](README.ar.md) · English**

NOVA is an experimental architecture project exploring a clearer execution contract between programs and computers.

It is not simply another general-purpose language with different syntax. NOVA investigates a typed execution graph whose operations have explicit inputs, outputs, dependencies, effects, and authority requirements. The long-term goal is to make programs easier to inspect, validate, schedule, and lower to different hardware targets.

> **Status: experimental v0.1 prototype.** This repository contains a Python JSON-graph validator and reference interpreter for a small integer/boolean subset. NOVA is not yet a production compiler, secure sandbox, native processor, formal proof system, or demonstrated performance improvement.

## The idea

~~~text
Human intent / AI-assisted authoring
                |
                v
        NOVA Text (v0.1 subset)
                |
          parser (v0.1 subset)
                |
                v
        NOVA Core Graph
                |
      validation + type checks
                |
                v
        reference runtime
                |
       future compiler backends
          /      |      \
        CPU     GPU   other devices
~~~

NOVA changes the **program-to-machine contract**. Instead of treating a program only as a sequence of low-level instructions, a program is represented as a graph of typed operations and explicit dependencies. This can make data relationships inspectable, expose independent work, and provide a defined place to validate effects and capabilities.

The physical hardware still executes its own machine instructions. NOVA does not claim that current CPUs directly execute arbitrary human intent or that a new processor is already implemented. The first target is a precise software representation and runtime that can eventually lower to existing hardware.

## Why explore NOVA?

1. **Operations with defined meaning:** every operation has a stable identity, version, typed contract, and specified failure behavior.
2. **Explicit dataflow:** inputs, outputs, and dependencies are represented directly rather than inferred from hidden execution order.
3. **Declared effects and authority:** memory, I/O, device access, and other side effects should be visible and capability-controlled.
4. **Parallelism from dependencies:** independent operations may be scheduled concurrently when their effects permit it.
5. **Portable semantics:** different backends should preserve the same defined behavior or reject unsupported operations.

These are design goals, not proven advantages. Claims about speed, compactness, safety, or productivity require tests and reproducible comparisons.

## What NOVA is — and is not

| NOVA is | NOVA is not |
|---|---|
| An experimental execution architecture and intermediate representation | A finished replacement for Python, Rust, C++, or processor ISAs |
| A typed graph of versioned operations | Plain English executed directly by a CPU |
| Designed for AI-assisted authoring and deterministic validation | A prompt template or LLM-only framework |
| Intended to target existing hardware first | A claim that binary machine code is no longer needed |
| A research path toward possible specialized hardware | A guarantee of universal speed, safety, or zero defects |

## Architecture layers

- **NOVA Text:** readable authoring and review syntax. A small line-oriented v0.1 subset is implemented in `src/nova/text.py` and lowers to Core Graph JSON; see [examples/add.nova](examples/add.nova). It has no capability or effect syntax yet.
- **NOVA Core Graph:** versioned JSON interchange graph of operations, typed values, and dependencies.
- **Validator:** checks graph structure, operation identity/version, exact input names, types, value references, constants, and dependency cycles.
- **Reference interpreter:** executes constants, checked i32 arithmetic (including truncating division and remainder), i32 comparisons, and boolean selection.
- **Effects and capabilities (first slice):** graphs declare capabilities (`capability log: Trace.Write`) and bind effectful nodes with `using log`. The validator checks declarations, authority match, and that conflicting effects are ordered by a dependency chain; the interpreter fails closed unless the environment grants a matching, unrevoked `Capability`, re-checked at each effect. Only one effect (`trace.write`) exists.
- **Backends:** an experimental Python-source backend (`src/nova/pybackend.py`) lowers validated graphs to straight-line Python for differential testing; lowering to native CPU/GPU toolchains is future work.

See [Architecture](docs/architecture.md) and the [v0.1 draft specification](spec/NOVA-IR-v0.1.md).

## Experimental integration with Explorer

A bridge in [Explorer](https://github.com/md1god/MDM1.org/tree/main/Explorer) archives multi-model discovery runs, acoustic measurements, hypotheses, and provenance in portable project records.

- The archive formats `NOVA-OBS/0.1` and `NOVA-OBS-ARCHIVE/0.1` are separate from the executable NOVA Core Graph.
- The bridge preserves raw observations, measurements, hypotheses, provenance, and limitations; it does not assign universal meanings to numbers or signals.
- This does not mean the current NOVA interpreter can execute or understand sensor streams, nor that Explorer translates bird, plant, or inanimate communication.
- A NOVA-side archive reader is not implemented yet. See the [integration contract](docs/explorer-integration.md).

This creates a reproducible data-gathering path for future experiments. It does not claim to abolish mathematics, physical data encoding, or to prove a new communication language.


## Run the reference prototype

Requires Python 3.10 or newer.

~~~bash
python -m pip install -e .
nova examples/add.json
nova examples/add.nova   # NOVA Text, same result
nova examples/trace.nova --allow-trace   # effect + capability demo
nova examples/inputs.nova --input x=40 --input y=2   # graph inputs
python -m unittest discover -s tests -v
~~~

The example computes 19 + 23 and returns:

~~~json
{
  "answer": 42
}
~~~

The current interpreter supports: core.const, core.i32.add.checked, core.i32.sub.checked, core.i32.mul.checked, core.i32.add/sub/mul.wrapping (two's-complement wrap, never fail), core.i32.div.checked, core.i32.rem.checked (truncating; zero divisor and INT_MIN / -1 are errors), core.i32.eq/ne/lt/le/gt/ge, core.bool.and/or/not, core.bool.select, core.input (caller-supplied i32 or bool), and the effectful core.i32.trace (requires a granted Trace.Write capability).

The file [examples/racing.nova](examples/racing.nova) is a **design sketch, not executable NOVA Text**. The parser rejects it (it uses `capability` declarations and operations that do not exist in v0.1).

## Browser verifier (no server)

`web/index.html` verifies receipts entirely in the browser: open it from any static host (or `python -m http.server` in `web/`), paste a receipt or choose a file, and it re-executes the program with `web/nova-verify.mjs` (dependency-free; SHA-256 via Web Crypto). The same module can be imported by Explorer: `import { verifyReceiptText } from "./nova-verify.mjs"` returns `{status: "verified" | "failed" | "unsupported", problems}`.

It supports i32/bool programs only; floats, `i64`, arrays, capabilities and effects are reported as `unsupported`, never as verified. CI cross-checks it against receipts produced by the Python implementation (valid, tampered and forged). "Verified" means reproducible, not authentic.

The earlier loopback HTTP bridge (`nova-serve`) has been removed; nothing needs a local server or token any more.

## Validation and tests

The test suite covers arithmetic, dependency ordering, unknown operations, type mismatches, cycles, overflow, exact operation input names, unexpected attributes, integer constant ranges, duplicate graph names, and invalid JSON module roots.

Validation establishes conformance to implemented rules. It does not prove that a program achieves its real-world goal, is secure against every attack, or is free of bugs.

## Resource limits

`validate_module`, `execute_module`, and `compile_graph` enforce `nova.Limits` before any expensive work: at most 64 graphs, 100,000 nodes per graph, 250,000 nodes in total, 256-character identifiers, and 64 capabilities per graph (override by passing your own `Limits`). The CLI and parser report an oversized integer literal as a normal error. These limits bound validation cost for hostile input; they are not a CPU-time or memory sandbox for execution.

## Experimental Python backend

`nova examples/add.nova --backend python` runs the same graph through generated Python; `--emit-python` prints the generated source. It exists to prove that a second implementation can pass the conformance suite and agree with the reference interpreter on 400 seeded random graphs (including overflow errors). It is **not** a native backend, makes no performance claim, and is not a sandbox: the generated code is built only from validated graphs and executed without builtins, but that is defence in depth, not a security boundary.

## Benchmarks

`python benchmarks/bench.py` compares the interpreter, the Python backend, and hand-written Python on synthetic graphs, with warm-up, repeated samples, and environment disclosure. One sandbox run is recorded in [benchmarks/RESULTS.md](benchmarks/RESULTS.md) with its caveats. These are not native-code measurements and show no advantage over native toolchains.

## Conformance suite

Run it from the command line with `nova-conformance conformance` (or `python -m nova.conformance conformance --backend python`); it prints failures only (`-v` lists every case) and exits 1 on any non-conformance, 2 if fixtures cannot be loaded. For debugging, `nova FILE --trace-nodes` prints every executed node's value to stderr (interpreter only).

`conformance/` holds data-driven fixtures: `valid/NAME.nova` with `NAME.expected.json` (expected outputs, optional trace, grants, and inputs) and `invalid/NAME.nova` with an `# expect-error:` header. `nova.conformance.run_case(case, execute)` accepts any executor with the signature `execute(module, graph_name, capabilities, inputs)`, so a future backend can be checked against the same cases as the reference interpreter. The corpus is an initial set; passing it does not establish full conformance with the draft specification.

## Roadmap

This section is the canonical plan. **Maintenance rule:** every PR that finishes a stage item must tick its box, update the stage status, and add a line to the [Roadmap log](#roadmap-log) in the same PR. Items are plans unless ticked, and a tick requires code and tests.

Status key: **Done** / **In progress** / **Planned**.

### Direction

NOVA is being shaped into a small language for *reproducible, checkable experiments*: a program, its inputs and its result are bound by SHA-256 digests; the program can state contracts that are checked; and anyone, including the MDM1 Explorer **in the browser with no server**, can re-execute the claim on an independent implementation. A language cannot discover anything by itself. What NOVA aims to provide is that a claimed finding (a counterexample, a checked identity over a finite range) can be independently re-checked, with an explicit list of what is proved and what is merely trusted.

### Ideas taken from other languages

| Source | Idea | Where it lands in NOVA |
|---|---|---|
| Anthropic **Rattle** (research preview, published 17 Dec 2026, Apache-2.0, stated as unmaintained and not audited) | Functions carry `requires`/`ensures` contracts that the toolchain turns into proof obligations; failed proofs block the build unless an explicit `--unproved` mode is used | Stage 5: contracts on graphs, verdicts recorded in receipts, unverified results always labelled as such |
| Rattle | A written threat model that lists the trusted base and known holes; the unverified binary and the front end are admitted to be trusted | Stage 6: `docs/THREAT_MODEL.md` and a "proved vs trusted" table |
| Rattle | Proofs are rechecked by a small independent checker; the self-hosted compiler must reproduce byte for byte | Stage 6: independent re-execution (Python interpreter, Python backend, browser JavaScript) must agree on digests; reproducible-build checks |
| Rattle | Honest scope: proofs do not catch a flawed specification | Stated in every receipt document: a verified receipt says nothing about whether the program tests the right hypothesis |
| Rattle | Agent skills that generate an implementation together with its proof | Stage 10: AI-authoring skills that must emit a program plus contracts plus a receipt |
| WebAssembly | Tiny deterministic spec, validate before run, spec-test suite shared by all engines | Already the model (validator, conformance suite); Stage 8 adds a WASM backend |
| Dafny / Why3 / Lean | Pre/post-conditions, SMT or tactics, proofs as artifacts | Stage 5 (runtime-checked contracts) then Stage 9 (static proofs: exhaustive-range certificates first, an external SMT solver later) |
| Rust | Explicit ownership, no hidden effects, `Result` instead of exceptions, checked arithmetic by default | Checked arithmetic is already the default; capabilities model effects; Stage 7 adds explicit casts and typed errors |
| Austral / Pony / capability systems | Authority is an unforgeable value handed in by the caller | Already present (`Capability`); Stage 7 adds scoping and attenuation |
| Futhark / Halide / MLIR / LLVM IR | Array dataflow, algorithm separated from schedule, SSA, dialects | Graph IR already SSA-like; Stage 10 separates schedule (parallel/GPU) from semantics |
| Nix / Bazel | Hermetic, content-addressed, reproducible builds | Receipts are content-addressed; Stage 6 adds a pinned reproducibility check in CI |
| Elm / total languages | No runtime exceptions in the core; every program terminates | `repeat` is compile-time only, so graphs always terminate; Stage 7 loops will carry static fuel |

### Stages

| Stage | Focus | Status |
|---|---|---|
| 0 | Execution contract and spec | In progress: draft spec; semantics need review and freezing |
| 1 | Core representation, validator, Text syntax, capabilities, limits | Done for the v0.1 subset (100+ conformance cases) |
| 2 | Reference runtime | In progress: checked/wrapping i32, div/rem, bool, inputs, f64 numerics, node traces; lifetimes and execution-time limits remain |
| 3 | Backends | In progress: experimental Python backend (differentially tested); no native backend; Python-only benchmarks |
| 4 | Verifiable discovery | In progress: receipts, browser verifier, Explorer integration, worked example, `repeat` done; a new-result example (4g) remains |
| 5 | Contracts | In progress: run-time `require`/`ensure` done; verdicts in receipts next |
| 6 | Independent checking and trusted-base documentation | Planned |
| 7 | Language growth | Planned |
| 8 | More backends (WASM, native) | Planned |
| 9 | Static proofs | Planned |
| 10 | Parallel/GPU scheduling and AI-assisted authoring | Planned |
| 11 | Hardware architecture research | Conditional on measured evidence |

#### Stage 4 — Verifiable discovery (in progress)
- [x] 4a Receipt format `nova.receipt/0.1` (canonical JSON, SHA-256) and `nova-receipt make|verify` on two Python backends.
- [x] 4b Worked example: `examples/euler_primes.nova` finds the known counterexample n=40; the receipt verifies and a forged one is rejected. This re-derives a known fact; it demonstrates the pipeline, not a new discovery.
- [x] 4c Compile-time `repeat` unrolling in NOVA Text (macro, not a runtime loop).
- [x] 4d **Browser verifier**: dependency-free JavaScript (`web/`) that re-executes i32/bool receipts locally with Web Crypto; unsupported operations are reported as "unsupported", never as verified. Cross-checked against the Python receipts in CI with Node.
- [x] 4e **Remove the local HTTP bridge** (`nova-serve`): verification runs in the browser, so no server, token or loopback port is needed.
- [x] 4f Explorer integration: MDM1.org PRs #704 (verifier + NOVA lab UI) and #705 (mirror resync that unblocked its CI) merged; Explorer holds a verbatim copy of `web/nova-verify.mjs`, which must be re-copied whenever it changes.
- [ ] 4g A second worked example that is not a known result, clearly labelled as to what was and was not established.

#### Stage 5 — Contracts (Rattle-inspired, runtime-checked first)
- [x] `require NODE` / `ensure NODE` in NOVA Text (graph `requires`/`ensures` lists, spec section 16): a failed precondition or postcondition stops the run, on both backends and in the JS verifier.
- [ ] Receipts record contract verdicts, including a *violated* `ensure` as a verifiable refutation (today a violated contract aborts the run, so no receipt exists). A failed contract is never reported as verified.
- [ ] An explicit "unchecked" label for runs executed without contracts.
- [x] Conformance fixtures for passing and failing contracts on every backend (`contracts-hold`, `contract-precondition-fails`, `contract-postcondition-fails`).

#### Stage 6 — Independent checking and trusted base
- [ ] `docs/THREAT_MODEL.md`: what the receipt proves, what it does not, which code is trusted.
- [ ] Proved-versus-trusted table in the README, updated with every stage.
- [ ] Digest agreement required across the Python interpreter, Python backend and JavaScript verifier on the whole conformance corpus, in CI.
- [ ] Reproducible-build check: two clean builds produce identical artifacts.
- [ ] Optional signatures for authorship (receipts alone do not say who made them).

#### Stage 7 — Language growth
- [ ] `i64` and explicit casts; typed error values instead of whole-run failure.
- [ ] Data-dependent loops with static fuel (a mandatory step bound), so termination stays guaranteed.
- [ ] Named subgraphs / functions and modules (imports) with content-hash pinning.
- [ ] Capability scoping and attenuation.
- [ ] Freeze v0.1 semantics and publish a v0.2 draft.

#### Stage 8 — More backends
- [ ] WebAssembly backend with differential tests against the interpreter.
- [ ] Native CPU baselines (C/C++/Rust) in the benchmark harness, then a native backend. No performance claim before measured evidence.

#### Stage 9 — Static proofs
- [ ] Exhaustive-range certificates: a checker proves "for all n in a finite range" claims by complete evaluation, with a size bound.
- [ ] Optional external SMT solver for symbolic contracts; proof artifacts stored next to receipts and rechecked by an independent small checker.

#### Stage 10 — Scheduling and AI-assisted authoring
- [ ] Parallel scheduling and a GPU experiment, with the schedule kept separate from the semantics.
- [ ] Agent skills that produce a program, its contracts and a receipt together, and refuse to report unverified output as verified.

#### Stage 11 — Hardware research
- [ ] Only if earlier stages produce measured evidence that justifies it.

### Roadmap log

- 2026-12-21: Stage 1–3 slices complete (see git history #3–#18); receipts, worked example and `repeat` (Stage 4a–4c) merged; full plan written with Rattle-inspired contracts and trusted-base stages.
- 2026-12-22: Stage 4d browser verifier (`web/`, cross-checked against Python in CI) and 4e removal of the local HTTP bridge merged. Explorer's `nova-runtime-client.js` still targets the removed bridge until 4f.
- 2026-12-22: Stage 4f merged. **Soundness fix**: the first browser verifier ignored graph `requires`/`ensures`, so a forged receipt for a graph whose contract fails verified as "verified". It now enforces contracts and reports any unknown field as `unsupported`; tests forge such receipts. The copy inside Explorer (`research/nova-verify.mjs`) must be refreshed.

See also [docs/roadmap.md](docs/roadmap.md) for the earlier per-stage notes; where the two differ, this section wins.

## Current limitations

- The NOVA Text grammar is a draft. It has no imports, user-defined operations, or runtime control flow; `repeat` is compile-time unrolling only.
- Receipts prove reproducibility only: no signatures, no effectful graphs, and the Explorer does not verify them yet.
- No native compiler backend, production runtime, secure sandbox, or hardware implementation exists.
- Effect and capability support is a first slice: one effect, no delegation, expiry, scoping, or resource model; capabilities are in-process Python objects, so the interpreter is still not a security boundary.
- The operation catalog and v0.1 semantics are drafts.
- No benchmark demonstrates that NOVA is faster, smaller, or more productive than existing alternatives.
- The interpreter is a reference prototype, not a security boundary.

## Repository layout

~~~text
.
├── README.md
├── README.ar.md
├── src/nova/       # Validator, interpreter, Python backend, CLI, receipts
├── tests/          # Validator, parser, receipts, browser-verifier and conformance tests
├── web/            # Browser receipt verifier (static, no server)
├── conformance/    # Data-driven valid/invalid fixtures
├── docs/
├── spec/
└── examples/
~~~

## Contributing

A proposal should include the problem, exact semantics, input/output types, effects and authority requirements, failure cases, security implications, a minimal example, conformance tests, and expected performance costs. Do not describe a feature as implemented until code and tests demonstrate it.

## License

MIT. See [LICENSE](LICENSE).
