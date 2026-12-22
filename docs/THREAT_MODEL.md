# NOVA threat model and trusted base

Status: v0.1, written 2026-12-22. It describes what exists today, not what is planned. Rattle's published threat model was the template (list what is trusted, admit the holes); NOVA is not audited.

## What a receipt proves

A receipt (`nova.receipt/0.1` or `/0.2`) says: *running the embedded module on the embedded inputs under NOVA's deterministic semantics produces exactly the recorded result (and, for 0.2, exactly the recorded `ensure` verdicts)*. Anyone can re-check this: `nova-receipt verify` re-executes on two Python implementations; `web/nova-verify.mjs` re-executes in a browser with no server. Digests (SHA-256 over canonical JSON) bind module, inputs, result and verdicts.

"Verified" therefore means **reproducible**. The verifier result also says whether contracts were `holds`, `violated` or `none` (unchecked).

## What a receipt does not prove

| Not proved | Why it matters |
|---|---|
| Who made it | No signatures. Anyone can build a valid receipt for any program. |
| That the program tests the stated hypothesis | A correct execution of the wrong experiment still verifies. |
| That the result is a new discovery | Reproducing a known fact verifies equally (`examples/euler_primes.nova`). |
| That `ensure` holds for all inputs | Contracts are checked on the one run in the receipt; they are not proofs. |
| Anything about effectful graphs | Receipts are made only for graphs that need no capabilities. |
| Anything outside i32/bool in the browser | f64 and arrays are `unsupported` there, never "verified". |
| Isolation or safety of running untrusted programs | The interpreter is not a sandbox (see below). |

## Trusted base (code you must trust for a "verified" to mean something)

| Component | Trusted for | Independent of the others? |
|---|---|---|
| Python interpreter (`core.py`) | Reference semantics | Reference |
| Python backend (`pybackend.py`) | Second implementation, differentially tested | Shares the validator and the Python runtime with the interpreter |
| `web/nova-verify.mjs` | Third implementation, written separately (BigInt, Web Crypto) | Own validator and arithmetic; i32/bool only |
| Python, Node, the browser, Web Crypto | Running all of the above | No |
| The conformance suite | Defining agreed behaviour | Written by the same authors as the implementations |
| Explorer's copy of the verifier | Must be byte-identical to NOVA's (header notes the source commit) | Copied manually; no automatic check yet |

Agreement of three implementations raises confidence in the semantics; it is not a proof, and a shared misunderstanding of the spec would be shared by all three.

## Known holes

1. **Not a sandbox.** Resource limits (`Limits`) bound graph size, depth and numbers at validation time. There are no execution-time step or memory budgets yet (roadmap Stage 7); a hostile graph can still be slow. Do not run untrusted receipts on a server you care about; the browser verifier runs in the page's own origin and is bounded by the same limits.
2. **Soundness history.** The first browser verifier ignored graph `requires`/`ensures`, so a forged receipt for a failing contract verified (found 2026-12-22, fixed in NOVA #25, mirrored to Explorer). Lesson: every field the verifier does not understand must make it answer `unsupported`, and each fix needs a test that forges the receipt.
3. **Manual mirroring.** Explorer holds a copy of the verifier. A stale copy fails closed (unknown format or field is `unsupported`), but CI does not yet compare the two files.
4. **Float semantics.** f64 behaviour is defined for Python only; the browser does not check it.
5. **Canonical JSON.** Digests assume sorted keys, ASCII escapes and integers within +/-2^53 in the browser; the verifier rejects anything else rather than guess.

## Rules for changing the verifier

- Any change to `web/nova-verify.mjs` needs a test that forges a receipt exploiting the old behaviour.
- Unknown fields, formats, operations and types answer `unsupported`, never `verified`.
- After a change, re-copy the file into Explorer in a separate, reviewed PR and bump its version.
