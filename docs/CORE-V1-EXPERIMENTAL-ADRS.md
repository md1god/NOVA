# Core v1 experimental ADRs (2026-12-25)

**Status vocabulary:** `ACCEPTED-EXPERIMENTAL` means the maintainer accepted a direction for prototyping and incremental implementation. It does **not** mean frozen, independently reviewed, or satisfied for the Core v1 freeze gate. `DEFERRED` means no choice is made now.

**Important:** No independent review has been completed for any decision below. `docs/ROADMAP-PROGRESS.md` item S0-1 remains `BLOCKED` until the declared v1 scope is accepted, the decision records are reviewed, and independent implementations agree on the normative suite.

**Arabic summary:** هذه قرارات تجريبية مقبولة من المشرف، وليست تجميدًا للغة ولا مراجعة مستقلة. C3 يشمل نصوص Unicode وتطبيعًا عربيًا مُصدَّرًا. التوقيع ومساعد البرهان مؤجلان، ولا يُعدَّل مستودع MDM1.org قبل موافقة مالكه.

## NOVA-ADR-0014 — C1: Canonical JSON serialization first
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Use strict canonical JSON as the normative v1 interchange encoding: defined field order, UTF-8, duplicate-key rejection, explicit numeric lexical rules, declared Unicode normalization/version policy, domain-separated hash scope, and version binding. A binary encoding is deferred; canonical JSON may later serve as its golden reference.
**Alternatives not chosen now:** binary-first encoding; flexible JSON with implementation-dependent field ordering.
**Validation / reconsideration:** cross-language golden vectors and rejection fixtures; reconsider a binary encoding when payload size or parsing cost is demonstrated, not before.
**Independent review:** not yet completed.

## NOVA-ADR-0015 — C2: Stable identifiers and source locations
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Prefer explicit names plus deterministic structural paths and source spans; generated identifiers must follow deterministic rules; macro expansion records provenance; diagnostics map back to source locations.
**Alternatives not chosen now:** random UUIDs; positional indices without structural identity.
**Validation / reconsideration:** deterministic rebuild checks and source-map round-trip tests.

## NOVA-ADR-0016 — C3: Type universe and conversions (with Unicode strings)
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Use a staged expansion (option 2) plus Unicode strings: `bool`, `i32`, `i64`, `u64`, `f64`, `f64[]`, explicit shape/tensor/matrix and record types, explicit conversions, and overflow/serialization rules. Add a Unicode string type with an exported, versioned Arabic normalization operation and fixtures. Units of measure and uncertainty remain a documented library layer rather than core primitive types.
**Alternatives not chosen now:** minimal-only scalar core; putting units/uncertainty/strings all into the primitive kernel without a staged conversion model.
**Validation / reconsideration:** boundary vectors, invalid-conversion fixtures, cross-language vectors, and an independent numeric oracle; Unicode normalization needs versioned fixtures and an independent Unicode oracle.
**Independent review:** not yet completed.

## NOVA-ADR-0017 — C4: Structured control flow and regions
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Adopt the draft structured-region direction while preserving existing `core.loop.fold` and `core.region.if` meanings. Typed parameters/yields, branch selection, loop condition order, state updates, termination limits, cancellation points, and ownership rules must be explicit and tested.
**Alternatives not chosen now:** unconstrained state-machine model; keeping only the v0.1 subset.
**Validation / reconsideration:** adversarial scope/type/cycle/limit tests and cross-backend vectors.

## NOVA-ADR-0018 — C5: Functions, modules, imports, recursion
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Define explicit module interfaces and deterministic linking. Recursion is not admitted to the v1 core initially; any later bounded recursion requires an explicit budget and a new decision record.
**Alternatives not chosen now:** unrestricted recursion; no module boundaries.
**Validation / reconsideration:** module-cycle, version-conflict, and deterministic-link tests.

## NOVA-ADR-0019 — C6: Error taxonomy and diagnostics
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Stable namespaced machine-readable error codes with fixed payload shapes; human messages are non-normative. Cover validation, execution, unsupported backend, capability, cancellation, resource exhaustion, and partial effects.
**Alternatives not chosen now:** numeric-only error IDs; free-form messages as the contract.
**Validation / reconsideration:** cross-implementation error-equivalence tests and negative fixtures.

## NOVA-ADR-0020 — C7: Memory, ownership, aliasing, and lifetime
**Status:** `ACCEPTED-EXPERIMENTAL` (narrows the deferred direction in NOVA-ADR-0008 for prototyping; not frozen)
**Decision:** Use immutable values with graph/region-scoped arenas and deterministic release on success, error, cancellation, and host cleanup where possible. External resources are released through explicit capability/cleanup rules. Full ownership/borrowing and tracing GC are not chosen for v1.
**Alternatives not chosen now:** Rust-style ownership/borrowing as the first core model; tracing GC; manual allocation as the default.
**Validation / reconsideration:** aliasing/lifetime, error-path cleanup, cancellation cleanup, resource-leak, and adversarial tests.

## NOVA-ADR-0021 — C8: Effects, capabilities, and authority lifecycle
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Effects require explicit host-granted capabilities with scope, expiry, revocation, delegation rules, ordering, and partial-effect reporting. Source declarations never grant authority.
**Alternatives not chosen now:** ambient OS permissions; no effects in Core.
**Validation / reconsideration:** confused-deputy, revocation-race, scope, ordering, and partial-effect tests; security review still required.

## NOVA-ADR-0022 — C9: Resource accounting and isolation
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Portable symbolic cost/fuel accounting plus host-enforced CPU/wall/memory limits and safe cancellation points. OS isolation is a separate host boundary and must not be claimed as a property proven by language validation.
**Alternatives not chosen now:** host-only limits without portable accounting; treating the interpreter as a sandbox.
**Validation / reconsideration:** equivalent limit outcomes across implementations and host tests; security/isolation claims require separate review.

## NOVA-ADR-0023 — C10: Determinism and reproducibility tiers
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Classify operations as pure, seeded, environment-dependent, or nondeterministic. Receipts record the tier and captured environment facts and must not overclaim determinism.
**Alternatives not chosen now:** binary deterministic/nondeterministic split; assuming everything is deterministic.
**Validation / reconsideration:** repeated-execution and environment-drift tests.

## NOVA-ADR-0024 — C11: Operation registry and versioning
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Extensible namespaced registry with semantic versions, deprecation rules, backend capability negotiation, and fail-closed rejection of unknown operations/versions.
**Alternatives not chosen now:** permanently closed registry; ungoverned open extension namespace.
**Validation / reconsideration:** version-negotiation, unknown-operation, and cross-backend capability fixtures.

## NOVA-ADR-0025 — C12: Concurrency and observable ordering
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Keep Core v1 sequential. Concurrency is deferred to a host/agent boundary or a later explicit decision; no shared-memory concurrency semantics are implied by the sequential core.
**Alternatives not chosen now:** structured concurrent core now; shared-memory threads.
**Validation / reconsideration:** revisit when a concrete workload and memory model exist.

## NOVA-ADR-0026 — C13: Backend conformance and independent implementation
**Status:** `ACCEPTED-EXPERIMENTAL` (requirement accepted; **not yet satisfied**)
**Decision:** Require normative conformance vectors plus a second independent verifier/runtime (sharing no semantic helper code) before any Core v1 freeze. Backend support profiles must be published and unsupported behavior explicit.
**Alternatives not chosen now:** a single reference implementation with self-tests only.
**Validation / reconsideration:** cross-language agreement on valid, invalid, boundary, and adversarial vectors; independent review required.

## NOVA-ADR-0027 — C14: ABI, FFI, and host integration
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Keep a frozen ABI/FFI out of the initial v1 core scope. Define only the host capability boundary needed for effects; revisit a concrete ABI after types, memory, and effects stabilize.
**Alternatives not chosen now:** C ABI now; WASM component ABI now.
**Validation / reconsideration:** revisit with two host-language prototypes once prerequisites are stable.

## NOVA-ADR-0028 — Transcendental functions stay outside the core
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Keep `exp`/`log`/`sin`/etc. out of the core operation set. If provided, they live in a versioned library with a named algorithm, documented accuracy/rounding behavior, and an independent numerical reference. Platform `libm` behavior is not a portable contract.
**Validation / reconsideration:** independent oracle vectors and cross-platform reproducibility tests before any library operation is marked stable.

## NOVA-ADR-0029 — Statistical extension API: Fisher, chi-square, and additional bootstrap statistics
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Use an explicit contingency-table API for Fisher/chi-square tests and a documented seeded bootstrap API for additional statistics, implemented with the same fail-closed limits as existing Track S operations and checked against independent statistical references (for example SciPy/R) with committed golden vectors.
**Alternatives not chosen now:** calling an external statistics runtime from inside NOVA; deferring all statistical work.
**Validation / reconsideration:** exact/boundary/error tests, independent reference comparisons, and documented unsupported backends.

## NOVA-ADR-0030 — Power and minimum-detectable-effect estimation
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Prefer documented seeded simulation for power/MDE, calibrated against an independent statistical reference and constrained by explicit work limits; document approximation limits and avoid presenting a null result as proof of absence.
**Alternatives not chosen now:** closed-form approximations only; external library calls inside Core.
**Version 1 implementation slice (S2-5):** `core.stats.power.two_proportion` estimates Monte Carlo power for a two-sided probability-ordering Fisher exact test with equal group sizes; `core.stats.mde.two_proportion` estimates the smallest positive increase over a baseline proportion that reaches a target simulated power. Both use SplitMix64, a 53-bit Bernoulli threshold, a fixed-seed common-random-number 24-step bisection for MDE, and explicit simulation/work bounds. The output is an empirical rejection fraction, not a confidence interval or a guarantee of future study power. Python interpreter and compiled-Python paths are implemented; Browser/WASM remain unsupported.
**Validation / reconsideration:** seeded reproducibility, independent exact-Fisher calibration vectors, work-limit and invalid-input tests; cross-backend implementation remains outstanding.

## NOVA-ADR-0031 — Receipt trusted-base metadata and effect assumptions
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Add new fields through a new optional receipt version (target `nova.receipt/0.3`), preserving `0.1`/`0.2`: record validator/numeric-kernel/runtime identities and explicit trusted assumptions for effectful steps; update both Python and browser verifiers together.
**Alternatives not chosen now:** mutating the closed v0.2 schema; storing metadata outside the digest.
**Validation / reconsideration:** cross-runtime verification fixtures, tamper tests, and compatibility tests for existing receipts.

## NOVA-ADR-0032 — Model-proposal workflow without ambient model execution
**Status:** `ACCEPTED-EXPERIMENTAL`
**Decision:** Do not run external/paid models or hold model credentials inside the repository workflow. A proposed experiment or finding may be supplied as data (JSON), then validated/replayed locally; human approval remains required for protected actions. S6-1 still depends on experiment replay (S4-3).
**Alternatives not chosen now:** direct model API integration in repository code; deferring the policy entirely.
**Validation / reconsideration:** schema/replay tests and an auditable proposal fixture; no secrets in payloads.

## NOVA-ADR-0033 — Explorer / MDM1.org coordination contract
**Status:** `ACCEPTED-EXPERIMENTAL` (only preparation authorized; **no MDM1.org edit before owner approval**)
**Decision:** Prepare a small cross-repository contract and plan in NOVA for a shared dataset/seed/expected-output fixture and an Explorer-to-NOVA submission/replay path. Changes in `md1god/MDM1.org` require a separate reviewed PR and explicit owner approval; S2-4 and S4-4 remain `BLOCKED` until then.
**Validation / reconsideration:** a committed contract document and fixture plan; any cross-repo implementation is gated on owner approval.

## NOVA-ADR-0034 — Optional authorship signatures
**Status:** `DEFERRED` (per maintainer instruction, 2026-12-25)
**Decision:** No signature envelope, algorithm, key lifecycle, or dependency policy is selected now. Receipts remain reproducibility evidence and do not establish authorship. Revisit with a security decision and cross-runtime verifier.

## NOVA-ADR-0035 — Machine-checked semantics and proof assistant/SMT
**Status:** `DEFERRED` (per maintainer instruction, 2026-12-25)
**Decision:** No proof assistant, SMT solver, kernel, or proof-artifact checker is selected now. S5-5 and S5-6 remain `BLOCKED`; NOVA-ADR-0012 stays in force.
