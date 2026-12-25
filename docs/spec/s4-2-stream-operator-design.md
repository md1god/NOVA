# S4-2 stream operator design (design-only, draft)

**Status:** Draft design/spec slice only. No runtime implementation. No code implementation. No DONE/complete/frozen claim.
**Scope:** deterministic stream operators over live log windows for common aggregates (mean/min/max/sum/windowed), consistent with the merged X-3 contract.
**Depends on:** `docs/spec/typed-stream-tensor-contract.md` (X-3 typed stream/tensor operation contract), ADR-0016 (C3 type universe, ACCEPTED-EXPERIMENTAL), ADR-0024 (C11 operation registry/versioning, ACCEPTED-EXPERIMENTAL), existing NOVA-OBS archive reader boundary (`src/nova/obs.py`, `docs/explorer-integration.md`).
**Blocked by / does not implement:** runtime implementation, S4-3 replay/executable archive dependencies, S6-1 streaming/runtime integration dependencies.

This document defines the S4-2 operator contract for converting live log observation windows into typed NOVA analysis inputs. It is design-only: no opcodes, no registry entries, no handlers, no schema/runtime code, and no behavior change are introduced by this slice.

## 1. Safety and consistency boundaries

- Consistent with X-3: this design reuses the X-3 tensor/stream value model (`dtype f64`, rank-1 stream as `f64[]`, explicit `nova.tensor-descriptor/0.1` descriptor, row-major rules, fail-closed limits).
- No implementation is implied. Any unknown/undeclared operation name or version MUST fail closed (ADR-0024).
- No numeric payload carries universal semantic meaning by itself. Values are typed data; meaning exists only in declared source/path/label/unit context.
- No silent coercion, truncation, normalization, NaN/Inf substitution, implicit dtype/rank conversion, or implicit padding/broadcast.
- Deterministic and pure only: same inputs + same op/version => same outputs. No capabilities, no effects, no randomness, no time, no filesystem/network/model access.
- OBS compatibility is read-only and fail-closed: archive reading/validation remains the existing NOVA-OBS boundary; this design adds no archive mutation or partial-result path.

## 2. Live log window source (OBS-compatible)

S4-2 "live log windows" are deterministic windows over a rank-1 finite `f64` stream extracted from a validated `NOVA-OBS-ARCHIVE/0.1` record.

Source contract (from X-3):
- Input series is obtained only through the X-3 OBS extraction boundary: a validated record, a JSON path (`source.path`) that resolves inside `raw` or `measurements` only, and an expected rank-1 finite `f64` descriptor.
- The extraction result is represented as a rank-1 `f64[]` (or equivalent `nova.tensor-descriptor/0.1` with `shape=[n]`, `semantics.kind="stream"`).
- `source.archiveFormat` MUST be `NOVA-OBS-ARCHIVE/0.1` when source metadata is present. `source.recordId` and `source.path` MAY be carried as provenance metadata; provenance carries no authenticity/representativeness claim.
- Missing path, wrong type, non-finite number, shape mismatch, limit excess, or extraction outside `raw`/`measurements` MUST fail closed with a typed error.
- Extraction copies values as parsed; it MUST NOT normalize, rescale, reinterpret units, or infer meaning.

"Live log" in S4-2 means successive observation/log samples supplied as data (a series/window input). It does not mean an ambient runtime stream, background subscription, transport protocol, or implicit mutable state.

## 3. Windowed aggregate operators (exact names)

The following names are reserved for future implementation. They are NOT registered today. A runtime that does not implement an operation/version MUST reject it fail closed (ADR-0024).

All operators are pure and deterministic (NOVA determinism tier: pure).

X-3 reserved `core.stream.f64.window.mean` and `core.stream.f64.window.sum` (contract names). S4-2 extends that reserved-name set with `core.stream.f64.window.min` and `core.stream.f64.window.max` as an S4-2 design extension (same naming/typing/determinism/fail-closed family); min/max are NOT reserved by X-3 itself.

| Operation | Inputs | Output | Typing / contract |
|---|---|---|---|
| `core.stream.f64.window.mean` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window arithmetic mean over a rank-1 finite `f64` stream. Per emitted window: accumulate with `math.fsum`-equivalent summation over the window values, then compute `mean = fsum(window_values) / float64(window)` as one IEEE-754 binary64 division with roundTiesToEven. No other rounding step. Result MUST be finite; non-finite result (e.g. overflow) MUST fail closed. |
| `core.stream.f64.window.sum` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window sum over a rank-1 finite `f64` stream. Per emitted window: `sum = math.fsum(window_values)` (fsum-equivalent, per window, independent window accumulation). Result MUST be finite; non-finite result (e.g. overflow) MUST fail closed. |
| `core.stream.f64.window.min` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window minimum over a rank-1 finite `f64` stream. Comparison domain is accepted finite `f64` values only (NaN rejected at validation). Total-order rule: numeric value ordering with IEEE-754 totalOrder signed-zero distinction: `-0.0` is less than `+0.0`; therefore a window containing both `-0.0` and `+0.0` (and no smaller value) yields `-0.0`. |
| `core.stream.f64.window.max` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window maximum over a rank-1 finite `f64` stream. Comparison domain is accepted finite `f64` values only (NaN rejected at validation). Total-order rule: numeric value ordering with IEEE-754 totalOrder signed-zero distinction: `+0.0` is greater than `-0.0`; therefore a window containing both `-0.0` and `+0.0` (and no larger value) yields `+0.0`. |

Naming follows ADR-0024 (`core.stream.f64.*`). Versions are assigned only when operations are registered; until then these names have no executable version.

### 3.1 Windowed framing (common to all operators)

- `series` is a rank-1 finite `f64[]` stream (live log window source after X-3 extraction).
- `window` is the number of contiguous samples per window (`i32`, positive).
- `step` is the advance between window starts (`i32`, positive).
- Window `k` (0-based output index) covers contiguous indices `[start, start + window)` where `start = k * step`.
- Only full windows are emitted. Emission condition: `start + window <= len(series)` (no partial window, no padding).
- Output length is `((len(series) - window) / step) + 1` using integer arithmetic when at least one full window exists; this is valid only when `window <= len(series)`. When `window > len(series)` the input is invalid (fail closed), not an empty/partial result.
- Output is a rank-1 `f64[]` in window order. No input mutation, no reordering, no missing-value padding.

### 3.2 Typing rules

- `series` element type is finite `f64` only (same domain as X-3: no NaN, +Inf, -Inf, bool, string, or missing value).
- `window` and `step` are `i32` arguments (NOVA integer scalar type). Values < 1 are invalid.
- Result is `f64[]`. A future typed-tensor return form may be considered only by a separate contract decision; this design keeps the X-3-compatible array return.
- No silent coercion between integer widths, float widths, or scalar/array forms.

### 3.3 Validation and evaluation order (fail closed)

Implementations MUST validate in this order (or an equivalent order that cannot accept an input rejected by this order):

1. **Operation identity:** operation name/version is known/registered. Unknown name or version => reject fail closed (ADR-0024). No handler runs.
2. **Input typing/arity:** `series` is rank-1 `f64[]` (or compatible typed stream descriptor resolved to rank-1 finite f64 stream); `window` and `step` are `i32` scalars. Wrong type/arity/shape-descriptor form => reject.
3. **Parameter range:** `window >= 1` and `step >= 1`. `window < 1` or `step < 1` => reject.
4. **Series domain/finitemess:** every series element is finite `f64` (no NaN, no +Inf, no -Inf). Non-finite/non-domain value => reject before window computation.
5. **Length/limit/index checks:** `len(series) >= 1` (empty series is invalid for windowed aggregate emission in this contract), `window <= len(series)`, `len(series) <= max_tensor_cells` (and `max_array_length`), and output-count/index arithmetic is checked. `window > len(series)` => reject (no partial window). Index arithmetic for `start = k * step` and `start + window` and output-count arithmetic MUST be overflow-safe (checked wide integer or equivalent) and MUST fail closed on overflow/wrap.
6. **Output limit:** computed output length MUST be <= `max_array_length`; otherwise reject fail closed (no partial output).
7. **Computation:** emit full windows in order. Any non-finite per-window result => reject fail closed (no NaN/Inf output).

This order means type/range validation happens before trusting numeric content for window emission, and limit/index safety is established before computation/output allocation.

## 4. Determinism

- Pure deterministic tier only.
- For identical validated inputs and identical operation/version, output elements and output length MUST be identical.
- No seeded randomness, no clock/time, no environment dependence, no host locale dependence.
- Floating-point behavior is constrained by the finite-`f64` domain: inputs are finite; non-finite inputs are rejected before computation; implementations MUST NOT produce or silently accept NaN/Inf outputs. If an operation cannot produce a finite `f64` result within its numeric contract, it MUST fail closed.
- Mean/sum use `math.fsum`-equivalent per-window accumulation as pinned above; mean applies one IEEE-754 binary64 roundTiesToEven division by `window`.
- Min/max use the pinned total-order signed-zero rule above over finite f64 values.
- Cross-backend agreement (interpreter/Python backend/WASM where supported) is required before any op is marked stable; unsupported backends must report unsupported/fail closed, never guess.

## 5. Limits and fail-closed rules

| Limit / rule | Default / rule | Source |
|---|---:|---|
| `max_tensor_cells` | 1,000,000 cells | X-3 / `Limits.max_array_length` |
| `max_array_length` | 1,000,000 elements (output also bounded) | existing NOVA array limit |
| `max_window` | `window <= len(series)` and `window <= max_tensor_cells` | X-3 / this design, fail closed |
| `max_window_count` | derived; output length <= `max_array_length` | existing limit |
| `window >= 1` | required | fail closed |
| `step >= 1` | required | fail closed |
| empty series | invalid (`len(series) == 0`) | fail closed |
| `window > len(series)` | invalid (no partial window) | fail closed |
| non-finite input | forbidden (NaN/+Inf/-Inf) | existing f64 rule / X-3 |
| non-finite result | forbidden; fail closed | this design |
| unknown fields/ops/versions | reject | ADR-0024 / schema fail-closed |
| shape/data mismatch (descriptor input) | reject | X-3 / no implicit reshape/pad/broadcast |
| integer overflow in index/length/output-count math | reject (checked arithmetic, no wrap) | fail closed |

Budget interaction (future implementation only): stream window ops MUST account work and cells in `Budget`/`Limits` the same way existing array ops do (input/output cells counted, work bounded). This design does not add runtime budget code.

## 6. OBS compatibility

- OBS archive format: `NOVA-OBS-ARCHIVE/0.1` (read-only, validated by existing fail-closed reader).
- Tensor/stream descriptor format: `nova.tensor-descriptor/0.1` (X-3 contract).
- Compatible source paths: numeric series selected from `raw` or `measurements` only, via explicit `source.path`.
- Incompatible/invalid for numeric extraction: `hypothesis`, `analysis`, `provenance`, missing paths, non-numeric values, non-finite numbers, and shape/type mismatches.
- OBS records remain data interchange evidence. Passing an OBS-derived stream through a window operator does not prove the observation is true, authentic, or representative.
- A valid descriptor or a valid operator result does not carry universal semantic meaning without declared context.

## 7. What remains blocked

This S4-2 slice is design-only. The following remain blocked:

- **Runtime implementation:** no `core.stream.f64.window.*` handlers are implemented/registered in `core.py`/`numeric.py`; no opcodes/types/dispatch/budget/runtime code are added.
- **S4-2 executable conversion path:** OBS archive/log extraction to executable NOVA analysis graph/input is not implemented; only the contract boundary is defined.
- **S4-3 dependency:** replay/provenance-aware execution surfaces that depend on S4-2 executable stream inputs remain blocked until S4-2 runtime/conversion exists.
- **S6-1 dependency:** streaming/runtime integration dependencies (S6-1) remain blocked; this design does not define a live transport, scheduler, ingestion service, or runtime subscription model.
- **Open X-3 decisions inherited:** shape/type encoding evolution, tensor-descriptor return form, dtypes beyond `f64`, ranks/strides/views/broadcasting, units/uncertainty attachment, and seeded sampling are deferred.

## 8. Conformance expectations and boundary/golden vectors (for future implementation)

Future implementation/conformance work (not in this slice) MUST include the vectors below. This slice records them as design boundary markers only; no runtime tests are added here because operators are not implemented.

Oracle strategy (deterministic): for each accepted case, compute expected output by the pinned per-op rule over the explicit input window values in order. `sum`/`mean` reference = Python `math.fsum` over each window (mean then divides by `window` as IEEE-754 binary64 division). `min`/`max` reference = total-order comparison over finite f64 with signed-zero rule (`-0.0 < +0.0` for min, `+0.0 > -0.0` for max); NaN is never present because inputs are pre-validated fail-closed. Validation-order cases assert fail-closed rejection (typed error category) before/without producing output.

```json name=s4-2-boundary-vectors
{
  "format": "nova-s4-2-boundary-vectors/0.1",
  "oracle": {
    "sum": "math.fsum per window; fail closed on non-finite result",
    "mean": "math.fsum per window / float64(window), IEEE-754 roundTiesToEven; fail closed on non-finite result",
    "min": "finite total-order minimum; -0.0 < +0.0; NaN rejected at validation",
    "max": "finite total-order maximum; +0.0 > -0.0; NaN rejected at validation",
    "validation_order": [
      "op_identity",
      "input_typing_arity",
      "parameter_range",
      "series_domain_finiteness",
      "length_limit_index_checks",
      "output_limit",
      "compute"
    ]
  },
  "accepted": [
    {
      "id": "representative_window2_step1",
      "series": [1.0, 2.0, 3.0, 4.0],
      "window": 2,
      "step": 1,
      "expect": {
        "mean": [1.5, 2.5, 3.5],
        "sum": [3.0, 5.0, 7.0],
        "min": [1.0, 2.0, 3.0],
        "max": [2.0, 3.0, 4.0]
      }
    },
    {
      "id": "window1_step1_identity",
      "series": [10.0, -5.0, 0.0],
      "window": 1,
      "step": 1,
      "expect": {
        "mean": [10.0, -5.0, 0.0],
        "sum": [10.0, -5.0, 0.0],
        "min": [10.0, -5.0, 0.0],
        "max": [10.0, -5.0, 0.0]
      }
    },
    {
      "id": "step_gt1_last_full_window_boundary",
      "series": [1.0, 2.0, 3.0, 4.0, 5.0],
      "window": 3,
      "step": 2,
      "expect": {
        "mean": [2.0, 4.0],
        "sum": [6.0, 12.0],
        "min": [1.0, 3.0],
        "max": [3.0, 5.0]
      },
      "note": "windows are [1,2,3] and [3,4,5]; [5] tail is not a full window"
    },
    {
      "id": "step_gt1_no_partial_tail",
      "series": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
      "window": 2,
      "step": 2,
      "expect": {
        "mean": [1.5, 3.5, 5.5],
        "sum": [3.0, 7.0, 11.0],
        "min": [1.0, 3.0, 5.0],
        "max": [2.0, 4.0, 6.0]
      }
    },
    {
      "id": "mean_sum_fsum_rounding_pin",
      "series": [0.1, 0.2],
      "window": 2,
      "step": 1,
      "expect": {
        "mean": [0.15000000000000002],
        "sum": [0.30000000000000004],
        "min": [0.1],
        "max": [0.2]
      }
    },
    {
      "id": "signed_zero_total_order",
      "series": [-0.0, 0.0],
      "window": 2,
      "step": 1,
      "expect": {
        "mean": [0.0],
        "sum": [0.0],
        "min": [-0.0],
        "max": [0.0]
      },
      "note": "min/max use total-order signed-zero rule; mean/sum are numeric zero"
    }
  ],
  "rejected": [
    {"id": "empty_series", "series": [], "window": 1, "step": 1, "error": "INVALID_ARGUMENT"},
    {"id": "window_lt_1", "series": [1.0], "window": 0, "step": 1, "error": "INVALID_ARGUMENT"},
    {"id": "step_lt_1", "series": [1.0], "window": 1, "step": 0, "error": "INVALID_ARGUMENT"},
    {"id": "window_gt_len_series", "series": [1.0, 2.0], "window": 3, "step": 1, "error": "INVALID_ARGUMENT"},
    {"id": "nonfinite_nan", "series": [1.0, "NaN"], "window": 1, "step": 1, "error": "INVALID_ARGUMENT"},
    {"id": "nonfinite_pos_inf", "series": [1.0, "Infinity"], "window": 1, "step": 1, "error": "INVALID_ARGUMENT"},
    {"id": "unknown_op_version", "op": "core.stream.f64.window.mean", "version": "99.99.99", "error": "UNKNOWN_OPERATION_OR_VERSION"},
    {"id": "obs_path_outside_raw_measurements", "source_path": ["hypothesis", "note"], "error": "INVALID_ARGUMENT"},
    {"id": "output_count_over_max_array_length", "series_len": 1000001, "window": 1, "step": 1, "error": "LIMIT_EXCEEDED", "note": "output length equals series_len and exceeds max_array_length=1000000"},
    {"id": "index_overflow_fail_closed", "series_len": 2147483647, "window": 2, "step": 2147483647, "error": "INVALID_ARGUMENT", "note": "start+window/index arithmetic must be checked and fail closed on overflow; no wrap"}
  ]
}
```

Coverage obligations (future implementation, not executed in this slice):
- representative windows, `window=1`, `step=1`, `step>1`, and last-full-window boundary;
- empty series, `window < 1`, `step < 1`, `window > len(series)`, and output-count overflow/limit rejection;
- non-finite input rejection (NaN/+Inf/-Inf);
- unknown op/version rejection (fail closed, ADR-0024);
- OBS extraction path rejection outside `raw`/`measurements` (X-3 boundary);
- integer overflow in index/output-count math rejection (checked arithmetic, no wrap);
- cross-backend equivalence or explicit unsupported/fail-closed behavior.

No conformance vectors or runtime tests are added here because the operators are not implemented.
