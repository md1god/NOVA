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
- **Effects and capabilities (first slice):** graphs declare capabilities (`capability log: Trace.Write`) and bind effectful nodes with `using log`. The validator checks declarations, authority match, and that conflicting effects are ordered by a dependency chain; the interpreter fails closed unless the environment grants a matching, unrevoked `Capability`, re-checked at each effect. Only one effect (`trace.write`) exists, and the HTTP bridge never grants capabilities.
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

## Optional local HTTP bridge (experimental)

The reference interpreter can be exposed to Explorer through an opt-in loopback-only HTTP service. It accepts NOVA JSON graph modules and returns interpreter outputs; it does not interpret raw sensor readings or infer semantic meaning.

~~~bash
python -m pip install -e .
# Generate a private random token of at least 32 characters, then:
# PowerShell:
$env:NOVA_BRIDGE_TOKEN = "<your-random-secret>"
$env:NOVA_ALLOWED_ORIGINS = "https://mdm1.org"
nova-serve
~~~

The service binds only to `127.0.0.1` (default port `8765`). Set `NOVA_ALLOWED_ORIGINS` to exact browser origins, comma-separated; no wildcard is accepted. Requests require `Authorization: Bearer <token>`. Endpoints: authenticated `GET /health` and `POST /v1/run` with JSON body `{"module":{...},"graph":"optional-name","inputs":{"optional":1}}`. Request bodies are limited to 1 MiB. Do not expose this development service to a public network or reuse its token elsewhere.

Explorer must be configured with the same local endpoint, token, and exact allowed origin. The bridge only runs the currently implemented NOVA v0.1 operations.

## Validation and tests

The test suite covers arithmetic, dependency ordering, unknown operations, type mismatches, cycles, overflow, exact operation input names, unexpected attributes, integer constant ranges, duplicate graph names, and invalid JSON module roots.

Validation establishes conformance to implemented rules. It does not prove that a program achieves its real-world goal, is secure against every attack, or is free of bugs.

## Resource limits

`validate_module`, `execute_module`, and `compile_graph` enforce `nova.Limits` before any expensive work: at most 64 graphs, 100,000 nodes per graph, 250,000 nodes in total, 256-character identifiers, and 64 capabilities per graph (override by passing your own `Limits`). The HTTP bridge additionally caps request bodies at 1 MiB and answers malformed JSON, absurd integers, and extremely deep nesting with 400 rather than 500; the CLI and parser report an oversized integer literal as a normal error. These limits bound validation cost for hostile input; they are not a CPU-time or memory sandbox for execution.

## Experimental Python backend

`nova examples/add.nova --backend python` runs the same graph through generated Python; `--emit-python` prints the generated source. It exists to prove that a second implementation can pass the conformance suite and agree with the reference interpreter on 400 seeded random graphs (including overflow errors). It is **not** a native backend, makes no performance claim, and is not a sandbox: the generated code is built only from validated graphs and executed without builtins, but that is defence in depth, not a security boundary.

## Benchmarks

`python benchmarks/bench.py` compares the interpreter, the Python backend, and hand-written Python on synthetic graphs, with warm-up, repeated samples, and environment disclosure. One sandbox run is recorded in [benchmarks/RESULTS.md](benchmarks/RESULTS.md) with its caveats. These are not native-code measurements and show no advantage over native toolchains.

## Conformance suite

Run it from the command line with `nova-conformance conformance` (or `python -m nova.conformance conformance --backend python`); it prints failures only (`-v` lists every case) and exits 1 on any non-conformance, 2 if fixtures cannot be loaded. For debugging, `nova FILE --trace-nodes` prints every executed node's value to stderr (interpreter only).

`conformance/` holds data-driven fixtures: `valid/NAME.nova` with `NAME.expected.json` (expected outputs, optional trace, grants, and inputs) and `invalid/NAME.nova` with an `# expect-error:` header. `nova.conformance.run_case(case, execute)` accepts any executor with the signature `execute(module, graph_name, capabilities, inputs)`, so a future backend can be checked against the same cases as the reference interpreter. The corpus is an initial set; passing it does not establish full conformance with the draft specification.

## Roadmap

Status key: **Done** = implemented and covered by tests; **In progress** = partly implemented; **Planned** = no code yet.

| Stage | Focus | Current state |
|---|---|---|
| 0 | Define the execution contract | In progress: draft spec; semantics need review and freezing |
| 1 | Core representation and validator | Done for the v0.1 subset: JSON + NOVA Text, capabilities/effects (first slice), resource limits, 100+ conformance cases |
| 2 | Reference runtime | In progress: checked/wrapping i32, div/rem, bool, inputs, f64 numerics, node traces; lifetimes and execution-time limits remain |
| 3 | Backends | In progress: experimental Python backend (differentially tested); no native backend; benchmarks are Python-only |
| 4 | **Verifiable discovery** (new focus) | In progress: execution receipts + `nova-receipt verify` (first slice). Worked example: Euler-polynomial counterexample (known result). `repeat` compile-time unrolling. Next: Explorer integration, i64/f64 casts, data-dependent loops |
| 5 | Parallel scheduling and GPU experiment | Planned |
| 6 | AI-assisted authoring and compact encoding | Planned |
| 7 | Security and formal semantics | Planned |
| 8 | Hardware architecture research | Conditional on measured evidence |

**Direction.** NOVA is being shaped into a small language for *reproducible experiments*: a program, its inputs and its result are bound together by SHA-256 digests, and anyone (including the MDM1 Explorer) can re-execute them on independent backends. A language does not discover anything by itself; what NOVA aims to provide is that a claimed finding, such as a counterexample or a checked identity over a finite range, can be independently reproduced. Receipts are not signatures, so they prove reproducibility, not authorship or that the program tests the stated hypothesis.

See the [detailed roadmap](docs/roadmap.md). Roadmap entries are plans unless explicitly marked implemented and backed by code and tests.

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
├── src/nova/       # Validator, interpreter, Python backend, CLI, bridge, receipts
├── tests/          # Validator, parser, bridge, and conformance-runner tests
├── conformance/    # Data-driven valid/invalid fixtures
├── docs/
├── spec/
└── examples/
~~~

## Contributing

A proposal should include the problem, exact semantics, input/output types, effects and authority requirements, failure cases, security implications, a minimal example, conformance tests, and expected performance costs. Do not describe a feature as implemented until code and tests demonstrate it.

## License

MIT. See [LICENSE](LICENSE).
