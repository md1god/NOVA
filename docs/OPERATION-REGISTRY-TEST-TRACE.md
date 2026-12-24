# Operation registry to test trace — Stage 0 (W0)

**Snapshot:** 2026-12-25  
**Source baseline:** `0455318f1b9489ada1fe0b8097a41911dc90e038`  
**Method:** direct reading of the operation registries in `src/nova/core.py`, `src/nova/numeric.py`, and `src/nova/int64.py`, plus the test bodies listed below. This is a static source-to-test trace, not a test execution or a complete branch-coverage report.

## Evidence rules

- **Direct** means a reviewed test body constructs or invokes the named operation (or the implementation helper where explicitly stated).
- **Partial** means the test covers only selected inputs, one backend, or one part of the operation contract.
- **Not established here** means the reviewed test bodies do not demonstrate the requested case. It does not prove that no other test or corpus case covers it.
- Python reference and compiled Python parity is not WASM parity. WASM support remains a separate, partial subset.

## Core integer and boolean operations

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.i32.add.checked` | `test_core.py::test_addition`, `test_checked_overflow_fails` | Direct success and overflow; graph-level negative/type cases also exist. |
| `core.i32.div.checked`, `core.i32.rem.checked` | `test_core.py::RegisteredIntegerAndBooleanOperationTests::test_checked_sub_mul_div_and_remainder_as_graph_operations` | Direct graph execution through both Python executors for signed truncation, remainder sign, zero divisors, checked MIN/-1 division overflow, and MIN%-1 = 0; helper grid test remains additional evidence. |
| `core.i32.sub.checked`, `core.i32.mul.checked` | `RegisteredIntegerAndBooleanOperationTests::test_checked_sub_mul_div_and_remainder_as_graph_operations` in `test_core.py` | Direct graph success and overflow cases through the reference and compiled Python executors. The 400-graph randomized differential test is additional broad evidence, not a per-operation hit guarantee. |
| `core.i32.add.wrapping`, `sub.wrapping`, `mul.wrapping` | `RegisteredIntegerAndBooleanOperationTests::test_each_wrapping_graph_operation_at_signed_boundary`; `WrappingSemanticsTests` also checks `wrap_i32` against ctypes | Each registered graph operation now has a direct signed-boundary case across both Python executors, in addition to helper oracle and randomized differential evidence. |
| `core.i32.eq/ne/lt/le/gt/ge` | `RegisteredIntegerAndBooleanOperationTests::test_all_i32_comparisons_on_equal_and_signed_extremes` | Deterministic direct graph tests for all six comparisons on equality and signed extremes, checked across both Python executors. |
| `core.bool.and/or/not` | `RegisteredIntegerAndBooleanOperationTests::test_boolean_and_or_not_truth_tables_as_graph_operations` | Direct truth-table graph tests cover all input combinations through both Python executors. |
| `core.bool.select` | `test_numeric.py::Validation::test_select_works_for_floats_and_arrays`; `RegisteredIntegerAndBooleanOperationTests::test_select_takes_each_branch_for_i32_and_bool` | Direct false-branch array test plus true/false i32 and bool graph cases through both Python executors. |
| `core.bool.assert` | `test_numeric.py::Scalars::test_assert` | Direct pass/fail behavior and Python reference/compiled parity. |
| `core.i32.trace` | `test_effects.py::EffectTests`; `test_effects.py::EffectHandlerFailureTests::test_handler_failure_aborts_without_rolling_back_prior_host_effects`; `test_pybackend.py::GeneratedSourceTests::test_revocation_checked_per_effect` | Direct reference-interpreter ordered-effect/grant tests, compiled per-effect revocation, and both-executor evidence that host-handler exceptions propagate while earlier host effects remain observable (no rollback). Other host-handler edge cases remain outside this test. |

## i64 operations and casts

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.i64.add/sub/mul/div/rem.checked` | `test_i64.py::I64Tests::test_checked_boundaries`, `test_division_truncates_toward_zero` | Direct selected boundaries, divide-by-zero, overflow, and reference/compiled parity for successful cases. Not an exhaustive arithmetic matrix. |
| `core.i64.eq/ne/lt/le/gt/ge` | `test_i64.py::I64ComparisonAndCastTests::test_all_comparisons_at_equal_and_extreme_values`; `test_browser_i64.py::BrowserI64::test_comparisons_and_explicit_casts` | Deterministic reference/compiled Python graph tests at equal and signed extremes, plus browser receipt verification for all six comparisons. |
| `core.i32.to_i64`, `core.i64.to_i32.checked` | `test_i64.py::I64ComparisonAndCastTests` checks exact i32 boundary widening and i64-to-i32 boundary narrowing/failure; `test_browser_i64.py` verifies browser receipts for successful casts | Direct graph tests on both Python executors and browser receipt verification for successful boundary casts. |
| Browser i64 | `test_i64.py` checks browser receipt verification when Node is available; `test_browser_i64.py` is listed in the inventory | Receipt verification is not, by itself, evidence that every i64 arithmetic/comparison/cast operation is independently implemented and covered in the browser. |

## f64 scalar and array operations

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.f64.add/sub/mul/div`, `neg/abs/sqrt`, `eq/ne/lt/le/gt/ge` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_f64_subtraction_and_all_comparisons`, plus existing scalar tests | Subtraction and all six comparison operations now have deterministic graph cases across both Python executors; existing tests cover selected arithmetic and unary/error cases. |
| `core.i32.to_f64` | `test_arithmetic_and_compare` | Direct widening from i32 to f64. |
| `core.f64a.len/get/append/min/max/dot` | `test_min_max_len_get_append_dot`, `test_array_errors`, `test_append_respects_array_limit` | Direct representative success, shape/index errors, and append limit. |
| `core.f64a.sum/mean/var.sample/std.sample` | `test_sum_is_exact_and_order_independent`, `test_mean_var_std_against_exact_oracles`, extreme-scale cases, and `test_numeric_properties.py` | Direct oracle/property/boundary evidence; variance/std use sample semantics. |
| `core.f64a.corr.pearson` | `test_pearson_against_exact_oracle_and_edge_cases`, `test_numeric_properties.py` | Direct exact-oracle, degeneracy, and extreme-scale cases. |
| `core.f64a.rank`, `core.f64a.corr.spearman` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_rank_spearman_and_standalone_spearman_permutation_graph_operations` and existing `test_spearman.py` | Direct graph invocation checks rank output and Spearman correlation, with Python reference/compiled parity. |
| `core.f64a.append` and arrays generally | `test_numeric.py` plus property tests | Input/constant array size limits are checked in selected paths; full limit consistency across every entry point remains open. |

## Statistical operation families

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.stats.permutation_test.corr` | `test_numeric.py::PermutationTests` | Independent seeded reference, determinism, signal/null behavior, and work/permutation limits. |
| `core.stats.permutation_test.mean_diff` | `PermutationTests::test_mean_diff`, `test_mean_based_resampling_uses_overflow_resistant_means` | Exact small-sample reference and minimum sample errors; further boundary coverage remains possible. |
| `core.stats.permutation_test.spearman` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_rank_spearman_and_standalone_spearman_permutation_graph_operations` | Direct graph test compares standalone Spearman permutation p-value with the permutation test on explicitly ranked inputs; both Python executors are checked. |
| `core.stats.cohens_d` | `test_bootstrap.py::Effects`, `test_numeric.py` extreme-scale case | Independent statistics oracle, error cases, and overflow-resistant paths. |
| `core.stats.bootstrap_ci.mean` | `test_bootstrap.py`, `test_numeric.py` | Determinism, ordered interval, rough coverage, argument validation, overflow-resistant means. |
| `core.stats.bootstrap_ci.corr`, `mean_diff` | `test_bootstrap_effects.py::BootstrapEffects::test_corr_matches_independent_implementation` and `test_mean_diff_matches_independent_implementation`; `test_numeric.py::RegisteredNumericOperationCoverageTests::test_bootstrap_correlation_and_mean_difference_graph_operations` | Independent helper-level SplitMix64/statistics oracles cover both calculations at 300 resamples. The added graph tests separately cover registered-operation dispatch, determinism, finite ordered interval shape, and reference/compiled Python parity. The independent oracle is not yet invoked through the graph node itself. |
| `core.stats.p_adjust.bonferroni/bh` | `test_numeric.py::PValues`, `test_adjusted.py` | Known examples, BH properties, invalid p-values, adjusted-only taint acceptance/rejection. |
| `core.stats.scan.corr.r/p` | `test_scan.py` | Column equivalence, malformed shapes, work budget, large-column empty-target guard. |
| `core.stats.scan.spearman.r/p` | `test_spearman.py::ScanSpearmanTests` | Column equivalence and adjusted-only/budget behavior. |
| `core.stats.confirm.bh` | `test_confirm.py` | Selected/not-selected, multiplicity threshold, sign agreement, zero effect, invalid inputs. |
| `core.stats.split.discovery/holdout` | `test_split.py` | Partition completeness/disjointness, determinism, equal-length alignment, invalid arguments. |



## CI verification — tested code snapshot

GitHub Actions test workflow **51681072647** completed successfully for the test/code snapshot at commit `64ae25c39936dff849c5619df4d9a61fe204a237a`:

- Python 3.10, 3.12, and 3.13: **469/469 unit tests passed on each version**.
- Interpreter conformance: **129/129**.
- Compiled Python backend conformance: **129/129**.
- WASM conformance: **93/129 supported cases**, **36 skipped as unsupported**, **0 failed**. Skipped cases are not counted as passes.
- Independent f64 oracle jobs: Ubuntu x64 and ARM64 both succeeded.
- Reproducibility experiment: 20/20 cases matched, 20/20 receipts reproduced, and 20/20 tampered results rejected.
- Browser receipt verification and the workflow examples/receipt checks succeeded.

Repository maintenance/security-quality audit **51681073048** also completed successfully, including workflow validation, Actions security checks, dependency/configuration scanning, and detected quality checks.

These results validate the tested code snapshot; subsequent changes in this PR are documentation-only. They do not establish unimplemented WASM support, full operation coverage, an independent bootstrap interval oracle, or full Stage 0 acceptance. W0 remains open.

## Remaining verification after these additions

1. Add deterministic hit counters or broader operation-specific generated-case assertions to establish systematic distribution across every operation in the randomized i32 differential graph corpus.
2. Add targeted parity cases for other implementations only where those backends claim support; do not infer WASM support from Python parity.
3. Strengthen bootstrap interval validation with independent deterministic reference calculations and explicit degenerate-resample behavior.
4. Review any remaining `core.i32.trace` host-handler edge cases beyond the newly tested exception propagation and non-rollback behavior; continue checking numeric limit/accounting paths.
5. Continue line-by-line source review and test/fixture inventory; this operation trace is not full Stage 0 acceptance.

6. Run the focused tests and complete CI matrix for this test-only expansion; record actual results before closing W0.

**W0 remains open.** This map intentionally records unestablished cases as gaps to verify, not as proven defects. The separate mean-difference work-budget accounting defect found during follow-up review is fixed and tracked in `FINDINGS.md`; its regression tests are pending CI on this branch.
