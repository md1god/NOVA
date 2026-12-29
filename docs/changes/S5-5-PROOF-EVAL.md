# S5-5 Proof System Evaluation (proposal)

## Scope
Documented evaluation for selecting a machine-checking path for NOVA stable-core semantics (S5-5). This is **not** a final owner-approved selection and does not implement S5-6.

## Acceptance criteria
- [x] Candidate proof/checking options compared with evidence-based criteria.
- [x] Recommendation recorded as proposal requiring owner decision.
- [x] No tool install/purchase/CI dependency added.

## Candidates (minimal)

| Option | Strengths | Costs/Risks | Fit for NOVA now |
|---|---|---|---|
| Lean 4 + small kernel-checked model | Strong proof kernel; good executable extraction story; active ecosystem | Learning/tooling cost; needs pinned version and small trusted base definition | Good for stable-core semantics once scope frozen |
| Coq | Mature kernel/small trusted base; strong metatheory tradition | Steeper workflow for some contributors; extraction/tooling choices needed | Good, but higher maintenance overhead |
| SMT-LIB + Z3 (or equivalent) | Good for bounded/arithmetic obligations; fast counterexamples | Not a full semantics kernel by itself; solver soundness/trust boundary must be stated | Good as supplement, not sole S5-5 kernel |
| K/Isabelle | Strong semantics frameworks | Heavy setup; likely too large for current slice | Poor near-term fit |

## Recommendation (proposal, owner decision required)
- **Phase A (S5-5):** Lean 4 kernel-checked model for a *frozen* stable-core subset (deterministic scalar/control-flow rules already documented), with explicit trusted base (Lean kernel + elaborator + pinned toolchain).
- **Phase B (supplement):** SMT-LIB/Z3 for bounded arithmetic/property obligations where encoding is straightforward; SMT results are evidence, not the semantic kernel.
- **Do not claim S5-6 complete** until a real checker/verifier runs in CI or a documented local command over proof objects.

## Evidence / constraints
- S0-1 is still blocked on real independent review/freeze gate.
- S5-5/S5-6 remain blocked in registry until owner selects path and a real checker exists.
- Current repo already has deterministic receipts/tests; proof objects can reference receipt digests but must not claim truth.

STATUS: partial
