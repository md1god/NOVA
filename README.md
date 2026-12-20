# NOVA
### Native Objective Virtual Architecture

NOVA is an experimental architecture project exploring a simpler execution contract between programs and computers.

It is not intended to be another general-purpose language with merely different syntax. NOVA explores a typed, effect-aware execution graph that an AI system can generate, a validator can inspect, and multiple backends can lower to existing hardware.

> **Status: experimental v0.1 reference prototype.**
> This repository contains a small Python JSON-graph validator and interpreter for a limited integer/boolean core. It is not a production compiler, secure sandbox, native processor, formal proof system, or performance result.

## The idea

~~~text
Human intent / AI-generated program
                |
                v
       NOVA Text / Core Graph
                |
       parse + type-check
       validate supported graph structure/types
                |
                v
        NOVA execution graph
                |
       scheduler + runtime
          /     |      \
         v      v       v
       CPU     GPU    other devices
          \     |      /
           native code
~~~

NOVA changes the **program-to-machine contract**. Rather than expressing all work as long sequences of low-level instructions, a program is represented as typed operations with explicit data dependencies, effects, resource boundaries, and execution requirements.

The hardware still uses its own physical instruction encoding. NOVA does not claim to replace binary electronics or make current CPUs execute arbitrary semantic intent natively. Initially, a runtime and compiler bridge NOVA to existing hardware. A future hardware design is a separate, evidence-driven stage.

## Why explore this?

The project investigates five principles:

1. **Meaningful operations:** common work is represented by well-defined operations, not opaque text or arbitrary macros.
2. **Explicit data and effects:** types, dependencies, memory access, I/O, and side effects are part of the program model.
3. **Safety boundaries:** resource access is capability-based and validated before execution.
4. **Parallelism as a first-class property:** independent work can be scheduled across CPU, GPU, and other devices.
5. **Portable semantics:** one program has the same defined meaning across supported backends, even when implementations differ.

These are hypotheses and design goals, not proven advantages. Improvements must be measured.

## What NOVA is — and is not

| NOVA is | NOVA is not |
|---|---|
| An experimental execution architecture and IR | A finished replacement for Python, Rust, C++, or an ISA |
| A typed graph with explicit effects and capabilities | Plain English interpreted at runtime |
| Designed for AI generation and deterministic validation | A prompt format or LLM-only framework |
| Intended to target existing hardware first | A claim that CPUs execute arbitrary intent directly |
| A path to investigate future hardware support | A guarantee of universal speed, safety, or zero bugs |

## Initial architecture

- **NOVA Text:** readable form for authoring, review, and debugging.
- **NOVA Core Graph:** typed, versioned graph of operations, values, dependencies, and effects.
- **Validator:** the current prototype checks JSON structure, supported operations, types, value references, and dependency cycles. Effect and capability validation are architectural requirements not yet implemented.
- **Runtime:** interprets the graph, manages resources, and schedules eligible operations.
- **Backends:** lower supported operations to existing CPU/GPU toolchains.
- **Semantic operation packages:** versioned operations with explicit contracts and failure behavior.

Read [Architecture](docs/architecture.md) and the [v0.1 draft specification](spec/NOVA-IR-v0.1.md).

## Illustrative example

This proposed NOVA Text sketch is **not executable code yet**:

~~~text
module racing_demo

capability world: World.Write
capability render: Render.Present

graph main {
  road = world.create_loop(segments: 64, surface: RoadSurface)
  cars = world.create_vehicles(count: 12, spawn: road.start)

  player = cars[0]
  ai_cars = cars[1..12]

  world.bind_player(player, controls: Input.Default)
  world.follow_path(vehicles: ai_cars, path: road, keep_inside: true)
  world.enable_collisions(cars)
  render.present(world)
}
~~~

The English-like spelling is not the key innovation. Each operation must resolve to a known, versioned definition with typed parameters, declared effects, capability requirements, precise semantics, and specified errors. Unknown operations must be rejected, never guessed.

## Roadmap

| Stage | Deliverable | Exit condition |
|---|---|---|
| 0 — Define | Architecture and v0.1 semantics | Ambiguities documented; examples reviewed |
| 1 — Core | Parser, typed graph model, validator | Valid/invalid test corpus passes |
| 2 — Runtime | Reference interpreter | Deterministic core tests pass |
| 3 — Native | First CPU backend | Correctness parity with interpreter |
| 4 — Parallel | Scheduler and GPU experiment | Measured workload demonstrates benefit |
| 5 — AI authoring | Constrained generation and diagnostics | Generated graphs validate reliably |
| 6 — Hardware research | Costed instruction/accelerator proposal | Evidence justifies hardware-specific work |

See [the detailed roadmap](docs/roadmap.md). Roadmap items are plans, not completed features.

## Run the reference prototype

Requires Python 3.10 or newer.

~~~bash
python -m pip install -e .
nova examples/add.json
python -m unittest discover -s tests -v
~~~

The example computes 19 + 23 and prints a JSON result containing 42. The current interpreter supports constants, checked i32 addition/subtraction/multiplication, i32 equality/less-than, and boolean selection. The accepted interchange format is JSON; the NOVA Text sketch is not parsed yet.

## Continuous integration

GitHub Actions runs the unit-test suite and executes the arithmetic example on pushes and pull requests.

## Current limitations

- No native compiler backend, production runtime, secure sandbox, or hardware implementation exists yet.
- Syntax and operation catalog are drafts and may change.
- No benchmarks establish that NOVA is faster or more compact than existing languages.
- Runtime capability enforcement and effect validation are not implemented yet.
- High-level operations must not become unbounded, opaque escape hatches.
- Portability depends on precise semantics and backend conformance tests.

## Repository layout

~~~text
.
├── README.md
├── src/nova/       # Reference validator, interpreter, and CLI
├── tests/          # Validator and execution tests
├── docs/
│   ├── architecture.md
│   └── roadmap.md
├── spec/
│   └── NOVA-IR-v0.1.md
└── examples/
    ├── add.json       # Executable JSON graph
    └── racing.nova    # Future operation-package sketch
~~~

## Contributing

Proposals should include the problem, semantics and failure cases, security implications, a minimal example, conformance tests, and expected performance costs. Do not describe a feature as implemented until code and tests exist.

## License

No license has been selected yet. Until a license is added, the repository should be treated as having no grant of permission to reuse, distribute, or modify its contents beyond rights provided by applicable law.
