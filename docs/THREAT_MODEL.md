# NOVA threat model and trusted base

Status: v0.1, written 2026-12-22. It describes what exists today, not what is planned. Rattle's published threat model was the template (list what is trusted, admit the holes); NOVA is not audited.

## What a receipt proves

A receipt (`nova.receipt/0.1`, `nova.receipt/0.2`, or `nova.receipt/0.3`) records a deterministic replay claim for its embedded module, inputs, and result. Version `0.2` additionally binds the `ensure` verdicts. Version `0.3` is for graphs that declare capabilities: it also digest-binds `trustedBase` identities and exact per-step `assumptions`. The currently supported `core.i32.trace` (`Trace.Write`) path is replayed as identity under an explicit host-grant assumption; the host effect and any external output are not performed or verified by the receipt. The Python verifier re-executes on the interpreter and Python backend; `web/nova-verify.mjs` independently replays only its supported subset and reports the rest as unsupported. Digests (SHA-256 over canonical JSON) bind the module, inputs, result, applicable contract verdicts, and version-specific metadata.

"Verified" therefore means **reproducible**. The verifier result also says whether contracts were `holds`, `violated` or `none` (unchecked).

## Formal proof status and future boundary

NOVA currently has **no formal proof kernel, no proof-carrying compilation pipeline, and no machine-checked theorem artifacts**. The existing `require`/`ensure` contracts are runtime checks; a receipt records their verdict for one execution. Passing tests, cross-backend agreement, and independent numeric oracle vectors provide finite evidence, not formal proof.

The proposal in [Proof artifacts and verification claims](PROOF-ARTIFACTS-001.md) is design-only. Until an independently executable checker and a versioned proof-artifact format exist, NOVA MUST NOT label a source program, backend, or generated binary `formally_proved` or `verified compiler`.

Any future proof claim must disclose its exact proposition, assumptions/axioms, trusted checker and toolchain, target model, and every unproved boundary. A proof about a model does not prove the model's correspondence to physical hardware or an operating system unless that correspondence is separately established.

## What a receipt does not prove

| Not proved | Why it matters |
|---|---|
| Who made it | No signatures. Anyone can build a valid receipt for any program. |
| That the program tests the stated hypothesis | A correct execution of the wrong experiment still verifies. |
| That the result is a new discovery | Reproducing a known fact verifies equally (`examples/euler_primes.nova`). |
| That `ensure` holds for all inputs | Contracts are checked on the one run in the receipt; they are not proofs. |
| External effect outcomes or host honesty | Version `0.3` records the supported `Trace.Write` steps as explicit host-grant assumptions and replays them as identity. It does not perform or prove the host effect or its external output. Versions `0.1` and `0.2` do not support graphs requiring capabilities. |
| Browser array/matrix operations and Track S statistics | The browser supports `f64[]` `len`, `get`, `core.f64a.dot`, `sum`, `mean`, `min`, and `max`, plus bounded `core.f64m.transpose` and `core.f64m.matmul` (at most 1,000,000 array/cell entries and 20,000,000 matrix-work units). The browser also replays deterministic Track S statistics (`f64a.rank`, `f64a.corr.spearman`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`) and bounded seeded `power.two_proportion`/`mde.two_proportion` (same default input/work limits, with a separate 5,000,000-unit browser replay cap; larger work is `unsupported`). Other PRNG-dependent Track S statistical operations (bootstrap, permutation, scan) remain `unsupported`, never "verified". Integer values outside ±2^53 in an `f64`/`f64[]` position are also unsupported rather than rounded. |
| Isolation or safety of running untrusted programs | The interpreter is not a sandbox (see below). |

## Trusted base (code you must trust for a "verified" to mean something)

| Component | Trusted for | Independent of the others? |
|---|---|---|
| Python interpreter (`core.py`) | Reference semantics | Reference |
| Python backend (`pybackend.py`) | Second implementation, differentially tested | Shares the validator and the Python runtime with the interpreter |
| `web/nova-verify.mjs` | Third implementation, written separately (BigInt, Web Crypto) | Own validator and arithmetic; i32/i64/bool, scalar-f64 subset, bounded `f64[]` operations including dot and bounded matrix transpose/matmul, deterministic and bounded seeded Track S statistics, bounded scalar loops, and the narrow v0.3 `Trace.Write` assumption path |
| Python, Node, the browser, Web Crypto | Running all of the above | No |
| The conformance suite | Defining agreed behaviour | Written by the same authors as the implementations |
| Explorer's copy of the verifier | Must be byte-identical to NOVA's (header notes the source commit) | Copied manually; no automatic check yet |

Agreement of three implementations raises confidence in the semantics; it is not a proof, and a shared misunderstanding of the spec would be shared by all three.

## Known holes

1. **Not a sandbox.** Validation `Limits` bound selected graph/input dimensions before execution. The reference interpreter additionally supports optional `Budget(max_steps, max_work)`: `max_steps` counts executed nodes; `max_work` estimates work for nodes, array arguments, and selected resampling operations. To keep loop accounting meaningful, `core.loop.fold` body graphs are restricted to scalar `bool`/`i32`/`i64`/`f64` values; arrays and variable-cost statistical operations are rejected in loop bodies, and each body evaluation is charged by its node count. These are interpreter-only controls, not wall-clock, CPU-time, or memory limits. The Python backend and browser verifier do not enforce the caller's `Budget`; the browser verifier has a separate fixed cap of 5,000,000 loop-body node evaluations. No runtime memory budget or OS-enforced isolation is provided. A hostile program may still consume excessive resources. Do not run untrusted programs in a process or origin you care about.
2. **Soundness history.** The first browser verifier ignored graph `requires`/`ensures`, so a forged receipt for a failing contract verified (found 2026-12-22, fixed in NOVA #25, mirrored to Explorer). Lesson: every field the verifier does not understand must make it answer `unsupported`, and each fix needs a test that forges the receipt.
3. **Manual mirroring.** Explorer holds a copy of the verifier. A stale copy fails closed (unknown format or field is `unsupported`), but CI does not yet compare the two files.
4. **Float and array semantics.** The browser verifier re-executes the supported scalar-f64 subset (arithmetic, comparisons, negation, absolute value, square root, and i32-to-f64 conversion), `f64[]` `len`/`get`/`core.f64a.dot`/`sum`/`mean`/`min`/`max`, and bounded `core.f64m.transpose`/`core.f64m.matmul`. Arrays/cells are capped at 1,000,000 and matrix work at 20,000,000 units. Outside the explicit replay list, Track S statistical operations remain unsupported; deterministic `f64a.rank`, `f64a.corr.pearson`/`corr.spearman`, `f64a.var.sample`/`std.sample`/`append`, `stats.cohens_d`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`, and bounded seeded `power.two_proportion`/`mde.two_proportion` (same default limits, 5,000,000-unit browser replay cap) are replayed by the browser verifier. Integers exactly at ±2^53 remain supported; integers outside that boundary in an f64/f64[] position are reported `unsupported` rather than rounded. Scalar-f64 agreement is covered by conformance tests and finite independent Decimal/exact-rational oracle vectors; array/matrix and power/MDE agreement has focused differential and edge-case tests. This is not proof of universal IEEE-754 equivalence across every target or input.
5. **Canonical JSON.** Digests use sorted keys and ASCII escapes. The browser parser preserves wide integer tokens as `BigInt` for the i64 subset; an integer outside the exactly representable boundary [-2^53, 2^53] in an f64/f64[] position is reported `unsupported` rather than rounded or misclassified as a failed receipt. Explicit decimal/exponent f64 tokens retain their floating-point sign, including `-0.0`.


6. **i64 independence.** The browser verifier implements signed i64 with JavaScript `BigInt` and has differential tests for arithmetic/overflow, comparisons, and casts. The Python reference interpreter and Python backend share `src/nova/int64.py`, so agreement between those two Python paths is not independent evidence for i64.

7. **Loop-reference verifier parity.** A review found that the browser verifier checked a loop body's output producer type but did not reject a non-`value` output port. Python rejected that malformed reference while the browser could accept it. The browser now checks the exact `.value` port and producer existence; a forged-receipt regression test covers the old failure mode (2026-12-23).

8. **Python backend precondition parity.** A review found that code generation reused the variable holding `requires` node IDs for the authority of `core.i32.trace`. When a required boolean node depended on a trace result, the generated backend could omit the precondition check while the reference interpreter enforced it. The variables are now separate, and a differential regression test covers effect-dependent preconditions (2026-12-23).

9. **Finite hostile-input fuzzing.** Fixed-seed mutation suites cover NOVA Text parsing, JSON module loading, structural validation, Python receipt verification, observation archive reading, and the browser verifier (1,500 mutations in total as of 2026-12-23). They require valid results or `NovaError`, and minimized regressions from earlier findings remain in focused test modules. Passing them is sampled evidence only; malformed inputs outside the seeds are not guaranteed to be crash-free.

10. **Conditional-region graph references.** Pure `core.region.if` graphs may nest to at most 16 levels. Recursive graph-reference cycles are rejected before execution or compilation, and the reference implementation performs this graph-reference analysis only after graph-count, per-graph node, and total-node limits have been enforced. Conditional regions remain scalar and effect-free. WASM now lowers pure `bool`/`i32`/`i64` branches lazily, including nested branches and branches inside bounded loop bodies; it does not enforce the interpreter's optional execution Budget and rejects unsupported branch types. The depth bound limits recursive validator, compiler, and browser-verifier traversal, but it is not a runtime sandbox or a general Core v1 control-flow guarantee.

## Execution-budget scope

| Control | Reference interpreter | Python backend | Browser verifier |
|---|---|---|---|
| Validation `Limits` | yes | yes (shared validator) | separate subset-specific limits |
| Node-step budget | optional `max_steps` | no | no |
| Estimated work budget | optional `max_work` | no | no |
| Fixed loop replay cap | n/a | n/a | 5,000,000 body-node evaluations |
| Wall-clock / CPU-time budget | no | no | no |
| Runtime memory budget | no | no | no |
| OS-enforced sandbox | no | no | no; browser origin isolation is supplied by the host, not NOVA |

The work estimator is a guardrail for selected operations, not a universal cost model. Budgets default to unbounded unless supplied by the caller. The current controls do not protect the Python backend or browser verifier from runtime exhaustion. A future common execution policy must define consistent semantics across backends and be enforced by a trusted host boundary.

## Rules for changing the verifier

- Any change to `web/nova-verify.mjs` needs a test that forges a receipt exploiting the old behaviour.
- Any new host-language exception or acceptance disagreement found by fuzzing needs a minimized regression test.
- Unknown fields, formats, operations and types answer `unsupported`, never `verified`.
- After a change, re-copy the file into Explorer in a separate, reviewed PR and bump its version.
