# Stage 0 test inventory and source-to-test map

**Snapshot:** 2026-12-25  
**Base:** `32268365c9efab9c321e9b864d4a9b691aaf2d2a`  
**Purpose:** static traceability inventory of test paths, imports, and declared test names.  
**Status:** partial audit evidence; not a proof of complete behavioral coverage.

## Scope and method

The recursive Git tree at the base contains 56 paths under `tests/`: Python test modules, JavaScript verifier/oracle tests, oracle-vector generators, and one Explorer archive fixture. The Python test modules were inspected for their imported NOVA modules and declared `test_*` functions. This is a static inventory; it does not mean every assertion, fixture, branch, or runtime behavior has been independently reviewed or executed in this pass.

## Source-to-test clusters

| Source area | Direct/representative test modules | What the test names/imports indicate | Remaining verification |
|---|---|---|---|
| Core schema, validation, graph ordering, arithmetic | `test_core.py`, `test_inputs.py`, `test_default_graph.py`, `test_verifier_agreement.py` | Schema rejection, types, graph ordering, input binding, default graph selection, verifier acceptance boundaries | Trace every operation handler in `core.py` to positive, negative, and boundary tests; inspect all validation branches |
| Limits and resource accounting | `test_budget.py`, `test_limits.py`, `test_limits_bench.py`, `test_loops.py`, `test_regions.py`, `test_scan.py` | Step/work/cell budgets, unequal-sample mean-difference charges, run-shared nested-region/loop step-work accounting, graph limits, loop/cell accounting, scan limits, benchmark smoke behavior | Confirm each limit is applied consistently at every public entry point; benchmark tests are not performance guarantees |
| Loop and conditional-region semantics | `test_loops.py`, `test_regions.py`, `test_wasm.py`, `test_text.py` | Body-first fold behavior, carry-forward state, bounds, laziness, branch validation, nesting/cycle rejection, parser extraction, WASM partial support | Inspect every malformed graph and backend-specific rejection path; preserve v0.1 semantics |
| Text frontend and CLI | `test_text.py`, `test_cli_errors.py`, `test_inputs.py`, `test_tools.py`, `test_limits.py` | Parsing, diagnostics, repeat expansion limits, duplicate fields, CLI errors/flags, module entry point, trace | Map every grammar production and CLI command/flag to tests; identify untested parser recovery and malformed UTF-8 cases |
| Python backend parity and generated code safety | `test_pybackend.py`, `test_core.py`, `test_loops.py`, `test_regions.py`, `test_numeric.py`, `test_inputs.py` | Conformance, randomized graph agreement, effect grants/revocation, hostile identifiers, no-builtins generation, compile reuse | Inspect generated source construction and all operation dispatches; add systematic differential coverage per operation |
| WASM backend | `test_wasm.py`, `test_regions.py` | Supported/unsupported conformance, arithmetic, errors, loops, conditional regions, depth limits, capability/trace rejection | Verify every opcode lowering and unsupported branch; report supported subset separately from interpreter coverage |
| Numeric and statistical operations | `test_numeric.py`, `test_numeric_properties.py`, `test_adjusted.py`, `test_bootstrap.py`, `test_bootstrap_effects.py`, `test_confirm.py`, `test_scan.py`, `test_spearman.py`, `test_split.py`, `test_f64_oracle.py`, `test_sqrt_oracle.py` | Exact/independent oracles, seeded reproducibility, statistical edge cases, multiple-testing rules, scan shape/budgets, array and floating-point boundaries | Build an operation-by-operation registry map; inspect oracle independence and vector provenance; distinguish statistical calibration from proof |
| Receipts and browser verifier | `test_receipt.py`, `test_contract_receipts.py`, `test_browser_verifier.py`, `test_browser_prototype_keys.py`, `test_browser_arrays.py`, `test_browser_f64.py`, `test_browser_i64.py`, `test_browser_contradictions.py`, `test_conformance_agreement.py`, `test_corpus_agreement.py`, `test_i64.py` | Canonical digest, exact receipt-envelope field types and digest-key sets, duplicate JSON-key rejection, aggregate module node-limit parity, Unicode code-point identifier-length parity, Python whitespace-set parity, tamper rejection, backend declaration, contract verdicts, browser replay, unsupported cases, cross-runtime schema agreement | Continue parser differential review and inspect unsupported-vs-invalid distinctions |
| Contracts and effects/capabilities | `test_contracts.py`, `test_contract_report.py`, `test_contract_receipts.py`, `test_effects.py`, `test_pybackend.py` | Preconditions/postconditions, report honesty, receipt verdicts, authority matching, revocation, ordered effects, host-handler exception propagation and non-rollback of prior side effects | Verify remaining host-handler edge cases; do not treat contracts as formal proofs |
| Explorer observation archive | `test_obs.py`, `test_fuzz_deterministic.py`, `tests/fixtures/explorer-archive.json` | Archive schema/provenance, hostile JSON, depth, deterministic mutation handling | Inspect every archive field/limit and ensure archive data remains separate from executable Core graphs |
| Conformance, fuzzing, and cross-implementation checks | `test_conformance.py`, `test_conformance_agreement.py`, `test_corpus_agreement.py`, `test_fuzz_deterministic.py`, `test_pybackend.py`, `test_wasm.py` | Valid/invalid corpus handling, browser agreement, deterministic malformed-input behavior, random graph comparisons | Confirm corpus completeness and independent reference implementations; inspect skipped/unsupported accounting |
| Experiments and committed receipts | `test_diabetes_scan.py`, `test_discovery.py`, `test_iris_experiment.py`, `test_muqattaat.py`, `test_muqattaat_pooled.py`, `test_nicomachus.py`, `test_quran_explore.py` | Reproducible committed examples, receipt replay, independent witness/report checks | Separate software correctness from scientific/domain validity; validate data provenance and external oracle assumptions |
| Repository automation and tooling | `test_dependabot_hygiene.py`, `test_tools.py`, `test_limits_bench.py` | Dependabot branch/PR hygiene, CLI/tool entry points, benchmark smoke execution | Review workflow permissions, branch protection, action pinning, and actual workflow execution separately |

## Non-Python test assets

The inventory also contains:
- `tests/js/test_f64_oracle.mjs` and `tests/js/test_sqrt_oracle.mjs`: JavaScript numeric oracle checks.
- `tests/js/verify.mjs` and `tests/js/verify_many.mjs`: browser-verifier command-line harnesses.
- `tests/generate_f64_oracle_vectors.py` and `tests/generate_sqrt_oracle_vectors.py`: vector-generation utilities.
- `tests/fixtures/explorer-archive.json`: an archive fixture, not an executable graph.

## Gaps and next steps

1. Read every test body and fixture, not only imports and declared test names.
2. See the [operation registry to test trace](OPERATION-REGISTRY-TEST-TRACE.md) for the first direct operation-family mapping. Continue by reviewing remaining test bodies, fixtures, and backend-specific paths; the trace explicitly distinguishes helper tests from graph-operation tests.
3. Inspect all 15 `src/nova/` files line by line and record function-level evidence.
4. Inspect browser verifier source and JS harnesses alongside Python receipt generation.
5. Re-run the complete CI matrix after any code change; this inventory itself does not claim a test run.
6. Mark uncovered operations and branches as gaps; do not infer coverage from a test module's filename.

## Acceptance rule

This map is a navigation aid for W0, not a coverage percentage and not Stage 0 acceptance. W0 remains open until every tracked path is accounted for, implementation claims are reconciled with tests, and each material operation has traceable positive, negative, boundary, and applicable cross-backend evidence.
