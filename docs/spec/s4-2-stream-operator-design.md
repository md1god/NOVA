# S4-2 stream operator design (design-only)

**Status:** Design/spec slice only. No runtime implementation. No code implementation.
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

| Operation | Inputs | Output | Typing / contract |
|---|---|---|---|
| `core.stream.f64.window.mean` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window arithmetic mean over a rank-1 stream. For each emitted window, mean is computed over finite `f64` values only (exact arithmetic/rounding defined by implementation contract at registration time; no NaN/Inf result is allowed). |
| `core.stream.f64.window.sum` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window sum over a rank-1 stream. Per-window sum uses exact finite summation semantics (`math.fsum`-equivalent per window) consistent with X-3. |
| `core.stream.f64.window.min` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window minimum over a rank-1 stream. Comparison is total over the accepted finite `f64` domain (no NaN). |
| `core.stream.f64.window.max` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window maximum over a rank-1 stream. Comparison is total over the accepted finite `f64` domain (no NaN). |

Naming follows ADR-0024 (`core.stream.f64.*`). Versions are assigned only when operations are registered; until then these names have no executable version.

### 3.1 Windowed framing (common to all operators)

- `series` is a rank-1 finite `f64[]` stream (live log window source after X-3 extraction).
- `window` is the number of contiguous samples per window (`i32`, positive).
- `step` is the advance between window starts (`i32`, positive).
- Window `k` (0-based output index) covers contiguous indices `[start, start + window)` where `start = k * step`.
- Only full windows are emitted. Emission condition: `start + window <= len(series)`.
- Output length is `floor((len(series) - window) / step) + 1` when at least one full window exists.
- Output is a rank-1 `f64[]` in window order. No input mutation, no reordering, no missing-value padding.

### 3.2 Typing rules

- `series` element type is finite `f64` only (same domain as X-3: no NaN, +Inf, -Inf, bool, string, or missing value).
- `window` and `step` are `i32` arguments (NOVA integer scalar type). Values < 1 are invalid.
- Result is `f64[]`. A future typed-tensor return form may be considered only by a separate contract decision; this design keeps the X-3-compatible array return.
- No silent coercion between integer widths, float widths, or scalar/array forms.

## 4. Determinism

- Pure deterministic tier only.
- For identical validated inputs and identical operation/version, output elements and output length MUST be identical.
- No seeded randomness, no clock/time, no environment dependence, no host locale dependence.
- Floating-point behavior is constrained by the finite-`f64` domain: inputs are finite; non-finite inputs are rejected before computation; implementations MUST NOT produce or silently accept NaN/Inf outputs. If an operation cannot produce a finite `f64` result within its numeric contract, it MUST fail closed.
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
| empty series | invalid for windowed aggregate emission unless a future contract explicitly defines it | fail closed |
| `window > len(series)` | invalid (no partial window) | fail closed |
| non-finite input | forbidden (NaN/+Inf/-Inf) | existing f64 rule / X-3 |
| unknown fields/ops/versions | reject | ADR-0024 / schema fail-closed |
| shape/data mismatch (descriptor input) | reject | X-3 / no implicit reshape/pad/broadcast |
| integer overflow in index/length math | reject | fail closed |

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

## 8. Conformance expectations (for future implementation)

Future implementation/conformance work (not in this slice) MUST include:
- valid windowed mean/sum/min/max vectors for representative live-log series;
- `window=1`, `step=1`, and `step>1` cases;
- empty series, `window < 1`, `step < 1`, `window > len(series)`, and output-length overflow rejection;
- non-finite input rejection (NaN/+Inf/-Inf);
- unknown op/version rejection (fail closed, ADR-0024);
- OBS extraction path rejection outside `raw`/`measurements` (X-3 boundary);
- cross-backend equivalence or explicit unsupported/fail-closed behavior.

No conformance vectors or runtime tests are added here because the operators are not implemented.
