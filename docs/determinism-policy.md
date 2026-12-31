# NOVA determinism and numerical tolerance policy (U13-6)

This document defines the determinism and numerical-tolerance policy for the
numeric-core operations exposed by `nova.numeric` (`NUM_OPS`) and their seeded
numeric primitives. It is a policy/specification layer over the implemented
contract; it does **not** change execution semantics.

Machine-readable source of truth: `nova.numeric.determinism_policy()` (format
`nova.determinism-policy/0.1`). The policy is JSON-serializable and deterministic.

## Global rules

- **Numeric format:** `f64` is IEEE-754 binary64. Integer ranges are as declared
  by each operation signature (`i32`, `u64`, etc.).
- **Rounding:** binary64 operations use host IEEE-754 roundTiesToEven behavior as
  exposed by Python/host primitives. Only correctly rounded primitives are used
  for core f64 arithmetic (`+ - * /`, unary neg/abs, `sqrt`); no transcendental
  functions are used by numeric-core ops.
- **NaN/Inf:** non-finite inputs or results are rejected with `NovaError`.
  NaN/Inf are never produced or accepted as numeric results.
- **Determinism target:** bit-identical results for the same operation and same
  inputs on conforming platforms/implementations following this policy.

## Seeded randomness / resampling

- **PRNG:** SplitMix64.
- **Seed:** `i32` seed input reduced modulo `2^64`.
- **Sampling:** unbiased rejection sampling; Fisher-Yates shuffle.
- **Determinism:** bit-identical PRNG stream for the same seed.
- **Permutation p-value:** add-one `(1 + count) / (B + 1)`, two-sided.
- **Tie tolerance:** `TIE_RTOL = 1e-12` (relative). A candidate statistic counts
  as at least as extreme when `abs(candidate) >= abs(observed) * (1 - TIE_RTOL)`.
  This errs on the conservative side.

## Per-operation policy

Every operation in `NUM_OPS` has a policy record with:
`op`, `family`, `determinism`, `number_format`, `rounding`, `nan_inf`,
`tolerance`, `notes`.

| Family | Operations (examples) | Tolerance / rule |
|---|---|---|
| `cast` | `core.i32.to_f64` | exact-ulp (exact for all i32 values). |
| `f64_arith` | `core.f64.add/sub/mul/div/neg/abs/sqrt` | exact-ulp; correctly rounded binary64 primitive; no transcendentals. |
| `f64_compare` | `core.f64.eq/ne/lt/le/gt/ge` | exact comparison on finite binary64; bool result. |
| `array_structural` | `core.f64a.len/get/append`, `core.f64m.transpose` | exact structural/index behavior; bounds/shape fail-closed. |
| `sum_mean` | `core.f64a.sum`, `core.f64a.mean` | exactly-rounded `math.fsum` (order-independent); mean uses ordinary path when safe, else exact rational fallback. |
| `dot` | `core.f64a.dot`, `core.f64m.matmul` | exactly-rounded `math.fsum` of binary64 products (order-independent). |
| `variance_std` | `core.f64a.var.sample/std.sample` | binary64 with scaled exact/rational fallbacks for overflow/underflow; non-finite => error. |
| `minmax` | `core.f64a.min/max` | exact selection over finite binary64 inputs. |
| `rank` | `core.f64a.rank` | exact average-rank rule; ties produce deterministic binary64 averages. |
| `corr` | `core.f64a.corr.pearson/spearman`, `core.stats.cohens_d` | binary64 deterministic; constant-input edge cases follow explicit error/defined behavior. |
| `permutation_test` | `core.stats.permutation_test.*`, `core.stats.scan.*.p` | seeded SplitMix64 + add-one p-value; tie rule uses `TIE_RTOL` conservative relative tolerance. |
| `bootstrap_ci` | `core.stats.bootstrap_ci.*` | seeded SplitMix64; deterministic percentile index/interval rule; non-finite/stat errors fail closed. |
| `p_adjust` | `core.stats.p_adjust.bonferroni/bh` | binary64 deterministic adjustment over finite p-values; bounds/ordering checked. |
| `scan` | `core.stats.scan.corr.r/spearman.r` | deterministic column-major scan; inherits correlation policy. |
| `exact_count` | `core.stats.fisher_exact`, `core.stats.chi_square` | exact integer/rational arithmetic; final p-value as binary64 rational division; no transcendentals. |
| `simulation` | `core.stats.power.two_proportion`, `core.stats.mde.two_proportion` | seeded SplitMix64 simulation; deterministic for same inputs/seed (not a statistical accuracy guarantee beyond the implemented estimator). |
| `split_confirm` | `core.stats.split.discovery/holdout`, `core.stats.confirm.bh` | deterministic split/confirm; inherits component policies. |
| `assertion` | `core.bool.assert` | exact bool assertion; failure is explicit error. |

## Notes / boundaries

- This policy covers numeric-core `NUM_OPS` and the seeded numeric primitives in
  `nova.numeric`. It does not by itself define WASM/native backend floating-point
  behavior outside the existing conformance/runtime contracts.
- `bit-identical` means identical binary64/value-level result for the same
  inputs under the stated contract; it is not a claim about wall-clock timing,
  performance, or statistical power.
- Where the implementation uses a deterministic fallback (e.g. rational/scaled
  variance fallback), the fallback is part of the contract and must remain
  deterministic.
