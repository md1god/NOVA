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
