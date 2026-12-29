# What NOVA borrows, and from whom

NOVA's strategic direction is described in the [universal roadmap](ROADMAP-UNIVERSAL.md); this page records selected design influences, while the broader [language/compiler research matrix](LANGUAGE-RESEARCH-MATRIX.md) is the comparative research register. The scientific Track S notes remain in the [historical technical roadmap](roadmap.md). NOVA aims for a language in which scientific claims are **executable,
reproducible and checkable**. No single language does this, so this page records which idea we take from which
language, what we deliberately leave behind, and the honest limits of each borrowed idea.

## Rattle (Anthropic, research preview, December 2026)

Rattle is a Rust-like language whose programs ship with machine-checked proofs, verified from the source's
intermediate representation down to x86-64 machine code. Facts below come from press coverage of the release, not from
reading its source; verify against the repository before depending on any detail.
Sources: [The New Stack](https://thenewstack.io/anthropic-rattle-verified-language/),
[DevOps.com](https://devops.com/anthropic-releases-rattle-a-rust-like-language-that-proves-code-correct-down-to-the-machine),
[Analytics India Magazine](https://analyticsindiamag.com/ai-news/anthropic-launches-rattle-a-new-programming-language-to-verify-ai-generated-code).

| Rattle idea | What NOVA does with it |
|---|---|
| `requires` / `ensures` contracts on functions | Implemented graph-level `require`/`ensure` checks over boolean nodes in v0.1; they execute at runtime and are not formal proofs. Function-level contracts and proof-backed guarantees remain future work |
| A failed proof **blocks the build** unless explicitly disabled (`--unproved`) | Any unproven or unchecked claim must be labelled in the result; a `supported` finding is impossible without its checks (S4) |
| A small, readable trusted base is named openly (front end, proof kernel, hardware model) | Every NOVA result states its trusted base: the validator, the numeric kernel, the Python runtime |
| Contracts "can say less than they appear to" | A contract report lists *what was checked*, so a weak contract is visible rather than silently comforting |
| A foreign call's contract is an **axiom**; one false axiom voids every guarantee | The current narrow `trace.write` capability effect is checked at runtime; receipts still refuse effectful graphs. Future file/network FFI contracts must be explicit trusted assumptions, not silently trusted guarantees |
| Stale proof caches once let false statements pass | Receipts (`nova.receipt`, already on main) are content-addressed; a changed module, input or output is detected on replay. Still open: record the trusted base inside the receipt |
| Agent Skills so AI agents write the implementation *and* the proof | S6: models propose experiments, the validator and replay are the judges |
| A ~500-line specification instead of a huge one | Specs stay short and exact; each operation has one contract and conformance fixtures |

What we do **not** copy: machine-code-level verification, a custom proof assistant, or Rust's ownership model. Those
solve memory-safety problems NOVA's immutable graph does not have. Rattle is also an unmaintained research
preview; we take its ideas, not a dependency.

## Blood (Anomaly, early pre-alpha, December 2026)

Blood is an MIT-licensed systems language from the OpenCode team. Facts below come from its README at tag v0.0.19
(`raw.githubusercontent.com/anomalyco/blood/v0.0.19/README.md`), read on 2026-12-29. Its own README warns: pre-alpha,
no backward compatibility before 1.0, known gaps in the ownership checker, and unaudited cryptography and TLS.
A video summary also claims refinement types (`type Month = u8 where ...`); the README does not document them, so
treat that one as unverified until the source or docs are read. Speed figures (ripgrep, jq) are the authors' own and
not independently reproduced.

| Blood idea | What NOVA does with it | Roadmap item |
|---|---|---|
| `needs { Service }` on a function and `provide { ... }` in tests that swap in a deterministic provider | Service effects: graphs declare needs, tests and receipts supply deterministic providers, and the receipt records which one ran. Builds on the existing capability slice. | U3-7 |
| Property tests with a seed, shrinking to a small input and a printed `--replay` command | Already started: seeded differential and property tests with shrinking (U1-4, partial). Keep the replay command idea. | U1-4 |
| Incremental `check` and `test` that skip work whose inputs cannot have changed | Content-addressed verification cache that must equal a full run. | U8-6 |
| Refinement types with `where` (video claim) | Named value types with a decidable predicate; a check is evidence for a value, not a proof. | U2-7 |
| `verify` model checking of a finite model | Already planned as finite-range and counterexample certificates (U12-3). | U12-3 |
| `race {}` and structured concurrency | Already planned in Stage 3 (typed errors, cancellation, structured concurrency) and Stage 13. | U3-3, U13 |
| Ownership checking without lifetimes | Not copied: NOVA's graph is immutable, so it does not have the aliasing problem. Revisit with the native backend (Stage 4). | none |

What we do **not** copy: its ownership model, its native UI library, or any code. It is a language that wants to win on
speed; NOVA's aim is one checkable meaning shared by several executors, so its ideas help only where they make that
meaning easier to verify.

## Other languages

| Language / system | Idea we take | Where |
|---|---|---|
| Rust | No null, errors as values, exhaustive checking, small core | all stages |
| Ada / SPARK, Eiffel | Design by contract; proving the *absence of runtime errors* | S5 |
| Dafny, Why3 | Verification conditions discharged by an SMT solver | S5 |
| Lean, Coq, Isabelle | A tiny trusted proof kernel; proofs as checkable objects | S5 |
| F# / Frink | Units of measure as types (a metre never adds to a second) | S1 |
| R, Julia, NumPy | Vectorised statistics as the everyday primitive | S1, S2 |
| Stan, PyMC | Models are declared, not scripted; uncertainty is a value | S4 |
| Nix, Unison | Content-addressed, reproducible, hash-identified artifacts | Stage 4 (receipts) |
| Haskell, Koka | Effects visible in types; purity by default | already: capabilities and effects |
| Pony, E, WebAssembly | Object capabilities; deterministic sandbox | already: capabilities |
| QuickCheck, Hypothesis | Property-based testing, shrinking | S5 |
| TLA+ | Specifying behaviour before implementing it | spec and conformance corpus |
| Futhark | Data-parallel semantics with a deterministic result | S7 |
| Python, Julia notebooks | Readable by non-programmers | NOVA Text |

## Principles that follow

1. **Evidence, not assertion.** A result is a value plus the means to re-derive it.
2. **Determinism first.** If two machines can disagree, the operation is not in the core.
3. **Fail closed.** Unknown, unverified and out-of-range all stop execution.
4. **Say what is trusted.** Every guarantee names its assumptions.
5. **A language cannot discover by itself.** It can make dishonest discovery hard and honest discovery cheap.
