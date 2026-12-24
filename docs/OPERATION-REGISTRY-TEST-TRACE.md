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
| `core.i32.div.checked`, `core.i32.rem.checked` | `test_core.py::DivisionSemanticsTests` exercises `i32_div`/`i32_rem` helpers on a grid | Helper semantics are tested, but this reviewed class does not execute graph nodes for both registered operations. Add graph-level truncation, zero-divisor, and MIN/-1 boundary cases. |
| `core.i32.sub.checked`, `core.i32.mul.checked` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` generates 400 seeded graphs from a pool that includes both operations | Randomized differential exercise is present, but the test does not assert per-operation hit counts or dedicated boundary cases. Explicit success/overflow graph cases remain desirable. |
| `core.i32.add.wrapping`, `sub.wrapping`, `mul.wrapping` | `WrappingSemanticsTests` tests `wrap_i32` helper against ctypes; the 400-graph seeded differential generator also includes all three graph operations | Helper-level oracle coverage plus randomized graph differential exercise; no per-operation hit count or dedicated graph boundary assertion is present. |
| `core.i32.eq/ne/lt/le/gt/ge` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` includes all six comparison operators in its seeded random-operation pool | Randomized reference/compiled differential exercise exists, but there are no deterministic per-operator truth tables or explicit signed-boundary comparison cases in the reviewed tests. |
| `core.bool.and/or/not` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` includes and/or/not in its seeded random-operation pool | Randomized differential exercise exists; deterministic truth-table cases and per-operation hit guarantees remain unestablished. |
| `core.bool.select` | `test_numeric.py::Validation::test_select_works_for_floats_and_arrays`; `test_pybackend.py` random generator includes i32 and bool selects | Direct false-branch array selection plus randomized differential exercise for i32/bool selection; deterministic true/false and per-type coverage remains incomplete. |
| `core.bool.assert` | `test_numeric.py::Scalars::test_assert` | Direct pass/fail behavior and Python reference/compiled parity. |
| `core.i32.trace` | `test_effects.py::EffectTests` directly runs ordered trace nodes and checks grants, wrong authority, revocation, and effect ordering; `test_pybackend.py::GeneratedSourceTests::test_revocation_checked_per_effect` covers compiled execution | Direct reference-interpreter effect tests and compiled revocation test are present. Continue checking partial-effect failure semantics and handler behavior. |

## i64 operations and casts

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.i64.add/sub/mul/div/rem.checked` | `test_i64.py::I64Tests::test_checked_boundaries`, `test_division_truncates_toward_zero` | Direct selected boundaries, divide-by-zero, overflow, and reference/compiled parity for successful cases. Not an exhaustive arithmetic matrix. |
| `core.i64.eq/ne/lt/le/gt/ge` | No comparison operation is invoked by the reviewed `test_i64.py` | Per-operator comparison coverage remains unestablished. |
| `core.i32.to_i64`, `core.i64.to_i32.checked` | No cast operation is invoked by the reviewed `test_i64.py` body | Exact widening and narrowing success/overflow cases remain unestablished. |
| Browser i64 | `test_i64.py` checks browser receipt verification when Node is available; `test_browser_i64.py` is listed in the inventory | Receipt verification is not, by itself, evidence that every i64 arithmetic/comparison/cast operation is independently implemented and covered in the browser. |

## f64 scalar and array operations

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.f64.add/mul/div`, `neg/abs/sqrt`, `eq` | `test_numeric.py::Scalars::test_arithmetic_and_compare`, `test_errors_are_never_nan_or_inf` | Direct selected success and error cases. `sub`, `ne`, and ordered comparisons are not demonstrated by these reviewed cases. |
| `core.i32.to_f64` | `test_arithmetic_and_compare` | Direct widening from i32 to f64. |
| `core.f64a.len/get/append/min/max/dot` | `test_min_max_len_get_append_dot`, `test_array_errors`, `test_append_respects_array_limit` | Direct representative success, shape/index errors, and append limit. |
| `core.f64a.sum/mean/var.sample/std.sample` | `test_sum_is_exact_and_order_independent`, `test_mean_var_std_against_exact_oracles`, extreme-scale cases, and `test_numeric_properties.py` | Direct oracle/property/boundary evidence; variance/std use sample semantics. |
| `core.f64a.corr.pearson` | `test_pearson_against_exact_oracle_and_edge_cases`, `test_numeric_properties.py` | Direct exact-oracle, degeneracy, and extreme-scale cases. |
| `core.f64a.rank`, `core.f64a.corr.spearman` | `test_spearman.py`, `test_numeric_properties.py` | Direct tie-ranking definition and rank-correlation relation; registry-level graph invocation for every operation is not demonstrated in the reviewed `test_spearman.py` cases. |
| `core.f64a.append` and arrays generally | `test_numeric.py` plus property tests | Input/constant array size limits are checked in selected paths; full limit consistency across every entry point remains open. |

## Statistical operation families

| Registry family | Reviewed evidence | Assessment / remaining gap |
|---|---|---|
| `core.stats.permutation_test.corr` | `test_numeric.py::PermutationTests` | Independent seeded reference, determinism, signal/null behavior, and work/permutation limits. |
| `core.stats.permutation_test.mean_diff` | `PermutationTests::test_mean_diff`, `test_mean_based_resampling_uses_overflow_resistant_means` | Exact small-sample reference and minimum sample errors; further boundary coverage remains possible. |
| `core.stats.permutation_test.spearman` | `test_spearman.py` checks adjusted-only raw-p rejection; scan test checks Spearman scan p-values | Direct standalone operation numerical/reference coverage was not established in reviewed cases. |
| `core.stats.cohens_d` | `test_bootstrap.py::Effects`, `test_numeric.py` extreme-scale case | Independent statistics oracle, error cases, and overflow-resistant paths. |
| `core.stats.bootstrap_ci.mean` | `test_bootstrap.py`, `test_numeric.py` | Determinism, ordered interval, rough coverage, argument validation, overflow-resistant means. |
| `core.stats.bootstrap_ci.corr`, `mean_diff` | `test_numeric.py::Statistics::test_mean_based_resampling_uses_overflow_resistant_means` exercises mean-diff; reviewed bootstrap tests focus on mean | Correlation and mean-difference interval-specific oracle/edge coverage is not established by the reviewed bootstrap module. |
| `core.stats.p_adjust.bonferroni/bh` | `test_numeric.py::PValues`, `test_adjusted.py` | Known examples, BH properties, invalid p-values, adjusted-only taint acceptance/rejection. |
| `core.stats.scan.corr.r/p` | `test_scan.py` | Column equivalence, malformed shapes, work budget, large-column empty-target guard. |
| `core.stats.scan.spearman.r/p` | `test_spearman.py::ScanSpearmanTests` | Column equivalence and adjusted-only/budget behavior. |
| `core.stats.confirm.bh` | `test_confirm.py` | Selected/not-selected, multiplicity threshold, sign agreement, zero effect, invalid inputs. |
| `core.stats.split.discovery/holdout` | `test_split.py` | Partition completeness/disjointness, determinism, equal-length alignment, invalid arguments. |

## Concrete next test work (no runtime changes made)

1. Add graph-level tests for i32 checked division/remainder, checked subtraction/multiplication, and each wrapping operation; do not substitute helper-only tests for registered-operation tests.
2. Add systematic truth tables for i32 comparisons and bool and/or/not, plus true/false selection cases across supported value types.
3. Add i64 comparison and cast tests, including narrowing boundaries and browser/reference agreement where supported.
4. Complete scalar f64 comparison coverage and graph-level standalone Spearman permutation coverage.
5. Add direct bootstrap interval tests for correlation and mean difference, including deterministic reference cases and degenerate resamples.
6. Trace `core.i32.trace` through effect validation, runtime dispatch, revocation/failure behavior, and both Python execution paths.
7. Run focused tests and the full CI matrix only after adding tests; this document records inspection, not execution.

**W0 remains open.** This map intentionally records unestablished cases as gaps to verify, not as proven defects. No runtime behavior was changed by this audit.
