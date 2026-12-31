# Core v1 readiness gate (U1-5)

## Goal
Freeze a stable Core v1 contract only after two independent implementations agree.

## Required evidence (all required before freeze)
| criterion | status | evidence |
|---|---|---|
| Normative Core contract/spec published | met (living) | docs/CORE-V1-SEMANTIC-DESIGN.mddocs/CORE-V1-DECISION-QUEUE.md |
| Deterministic conformance suite exists | met | `tests/test_conformance_suite.py`, `tests/test_conformance_agreement.py`, CI conformance runs |
| Reference interpreter implementation | met | src/nova/core.py + Python tests/CI |
| Second independent implementation | not met | No second independently developed compiler/runtime with agreement record; existing backends (WASM/C/browser/Python lowering) are in-repo/reference-derived and not an independent implementation agreement gate |
| Cross-implementation agreement record | not met | No signed/recorded agreement artifact showing two independent implementations produce identical accepted/rejected outcomes for the frozen suite |
| Known semantic blockers closed/deferred explicitly | partial | decision queue exists; freeze not declared |

## Gate decision
**NOT READY TO FREEZE**. Core v1 contract remains a living candidate contract.

## What would satisfy "two independent implementations agree"
- Implementation A and B developed/reviewed independently (separate codebases or clearly independent ownership/review).
- Both run the same frozen conformance corpus and normative error/receipt rules.
- A published agreement report records identical pass/fail/diagnostic-class outcomes (or documented allowed differences) for the frozen scope.
- Maintainer records the freeze decision with hash/version.

## Limits
- This document is a readiness gatenot a freeze declaration.
- Existing CI/backend parity is evidence of consistencynot independent-implementation agreement.
