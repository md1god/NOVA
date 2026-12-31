# Typed stream/tensor operation contract (X-3, draft)

**Status:** Draft contract plus partial X-3 data-boundary implementation. `src/nova/tensor.py` now validates descriptor objects and extracts finite numeric arrays from validated OBS archives; no stream/tensor operation is implemented in NOVA Core.
**Scope:** minimal typed contract for analysis-oriented tensor/stream values and operation names, grounded in ADR-0016 (C3 type universe, ACCEPTED-EXPERIMENTAL) and ADR-0024 (C11 operation registry/versioning, ACCEPTED-EXPERIMENTAL).
**Depends on:** existing `f64[]` value/operation surface (`src/nova/numeric.py`, `spec/NOVA-IR-v0.1.md` section 14) and the read-only NOVA-OBS archive reader (`src/nova/obs.py`, `docs/explorer-integration.md`).

This contract is a prerequisite for converting observation data into typed NOVA analysis graphs (roadmap S4-2). The current runtime slice implements descriptor validation and explicit numeric-path extraction only. It does not convert archives into executable graphs, execute graphs, or add Core opcodes.

## 1. Non-goals and safety boundaries

- No implementation is implied. An unknown/undeclared operation name or version MUST fail closed (ADR-0024).
- No numeric payload carries universal semantic meaning by itself. A tensor/stream is typed data; meaning comes only from declared source, units/labels, and analysis contract.
- No silent coercion, truncation, normalization, NaN/Inf substitution, or implicit dtype/rank conversion.
- No filesystem/network/model access. OBS extraction is a pure data-shape mapping contract; reading archives remains the responsibility of the existing fail-closed reader.
- No claim that a valid descriptor proves the observation is true, authentic, or representative.

## 2. Value model

### 2.1 Dtypes

This slice defines dtype `f64` only.

| dtype | element domain | notes |
|---|---|---|
| `f64` | IEEE-754 binary64 finite number | NaN, +Inf, -Inf, booleans, strings, and missing values are invalid. JSON integers are accepted only where the existing NOVA f64 input rule already accepts them (round-to-nearest-even to finite binary64). |

Other dtypes (`i32`, `i64`, `u64`, `bool`, complex, decimal) are deferred to future typed contracts per ADR-0016.

### 2.2 Shape and rank

A tensor shape is an ordered list of dimension sizes `[d1, ..., dk]`.

- `rank` is `k` (the number of dimensions).
- This slice allows rank 1 through rank 4. Rank > 4 is invalid (fail closed) until a future contract expands it.
- Every dimension MUST be an integer >= 1.
- `cell_count` is the arithmetic product of all dimensions. `cell_count` MUST equal `len(data)`.
- `cell_count` MUST be <= `max_tensor_cells`. The default limit is 1,000,000, matching existing `Limits.max_array_length`; an implementation MAY impose a smaller host/budget limit and MUST fail closed when exceeded.
- Rank 1 is a **vector**. A **stream** is a rank-1 vector whose elements are ordered samples/observations; "stream" is semantic ordering, not a transport protocol.
- Rank 2 is a **matrix** in row-major order. This matches the existing scan convention where a matrix is passed as flat `f64[]` plus `columns`.
- Rank 3-4 are tensors with explicit shape; no implicit broadcasting.

### 2.3 Canonical representations

**Rank-1 (existing compatible):** a plain `f64[]` value (JSON array / NOVA array value) is the canonical rank-1 representation. Existing `core.f64a.*` and `core.stats.*` operations continue to use it.

**Explicit descriptor (contract object):** `nova.tensor-descriptor/0.1` is the canonical machine-readable descriptor for a typed tensor/stream value or extraction expectation:

```json
{
  "format": "nova.tensor-descriptor/0.1",
  "dtype": "f64",
  "shape": [3],
  "data": [0.12, -3, 1e-7],
  "order": "row-major",
  "semantics": {"kind": "stream", "label": "samples"},
  "source": {
    "archiveFormat": "NOVA-OBS-ARCHIVE/0.1",
    "recordId": "nova-observation-9b4a4cb1-f0f7-4a02-91fe-035c687d56a2",
    "path": ["raw", "samples"]
  }
}
```

Rules:
- `format`, `dtype`, `shape`, `data` are required.
- `order` is optional; when present it MUST be `"row-major"`.
- `data` is row-major flat data. For rank 1, index `i` is element `i`. For rank 2 with shape `[rows, cols]`, index is `row * cols + col`.
- `semantics.kind` is `tensor` or `stream` (semantic label only; both use the same dtype/shape/data rules).
- `source` is optional provenance metadata for values extracted from an OBS archive. It carries no authority and does not make the data authentic.
- Unknown fields are invalid for this schema version (fail closed).
- The descriptor is data; it is not NOVA-IR and MUST NOT be passed to `nova run` as a module.

## 3. OBS extraction boundary (contract only)

An OBS-to-tensor extraction is a deterministic mapping from a validated `NOVA-OBS-ARCHIVE/0.1` record to a tensor descriptor.

Inputs (contract):
- A validated archive record (read by `nova.obs.read_archive` / `nova-obs`; no partial results).
- A JSON path (`source.path`) whose tokens are object keys or non-negative array indexes.
- An expected descriptor shape/dtype (`dtype`, `shape` or an explicit rank-1 expectation).

Rules:
- The path MUST resolve inside `raw` or `measurements` only. Resolving into `hypothesis`, `analysis`, `provenance`, or other non-measurement fields is invalid for numeric tensor extraction.
- The selected value MUST be a JSON array matching the expected shape and finite `f64` elements.
- Missing path, wrong type, non-finite number, shape mismatch, or limit excess MUST fail closed with a typed error.
- Extraction copies values as parsed; it MUST NOT normalize, rescale, reinterpret units, or infer meaning.
- The resulting descriptor MAY record `source.archiveFormat`, `source.recordId`, and `source.path`.

This boundary is intentionally small. Executable archive conversion is deferred to S4-2.

## 4. Proposed operation contract (reserved names, not implemented)

The following names are reserved for future implementation. They are NOT registered in `core.py`/`numeric.py` today. Any runtime that does not implement an operation/version MUST reject it fail closed (ADR-0024).

All operations below are **pure** and **deterministic** (NOVA determinism tier: pure). No capabilities, no effects, no randomness, no environment dependence.

| Operation | Inputs | Output | Contract | Fail-closed conditions |
|---|---|---|---|---|
| `core.tensor.f64.reshape` | `array:f64[]`, `shape:f64[]` (or a future shape type; see note) | `tensor`/`f64[]` representation (implementation-defined by a future type decision) | Reinterprets flat data as row-major tensor with explicit shape. Total cells must equal `len(array)`. No data movement/reordering beyond shape metadata. | unknown op; non-finite/negative/non-integer shape element; rank <1 or >4; cell product != len(array); product overflow; product > max_tensor_cells. |
| `core.tensor.f64.shape` | `tensor` | shape representation | Returns the explicit shape. | unknown op; invalid tensor value. |
| `core.tensor.f64.flatten` | `tensor` | `f64[]` | Returns row-major flat data. | unknown op; invalid tensor value; cell count > max_array_length/max_tensor_cells. |
| `core.tensor.f64.index` | `tensor`, `indices...` | `f64` | Reads one element by explicit indices. | unknown op; rank mismatch; index out of bounds; non-integer index. |
| `core.stream.f64.window.mean` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window mean over a rank-1 stream. Windows are contiguous `[i, i+window)`. | unknown op; empty series/window <1/step <1; window > len(series); non-finite input; output length limit exceeded. |
| `core.stream.f64.window.sum` | `series:f64[]`, `window:i32`, `step:i32` | `f64[]` | Deterministic sliding-window exactly-rounded sum (`math.fsum` semantics per window). | same as window.mean. |

**Shape input note:** existing NOVA has no integer-array/shape type. A future implementation must choose one explicit representation (for example a dedicated `shape` type, a `i32[]`/`u64[]` type, or a validated rank-2 metadata encoding) before these names become executable. This contract reserves the names/semantics but does not freeze that encoding detail.

**Naming note:** names follow ADR-0024 namespacing (`core.tensor.f64.*`, `core.stream.f64.*`). Versions are to be assigned when operations are registered; until then they have no executable version.

## 5. Limits and fail-closed rules

| Limit | Default / rule | Source |
|---|---:|---|
| `max_tensor_cells` | 1,000,000 cells | aligned with `Limits.max_array_length` |
| `max_rank` | 4 | this contract slice |
| `max_shape_dim` | 1,000,000 | bounded by max_tensor_cells/product rule |
| `max_window` | <= series length and <= `max_tensor_cells` | fail closed |
| `max_window_count` | derived; output array <= `max_array_length` | existing limit |
| `max_stream_work` | at most 20,000,000 window-element visits (`window_count * window`) | X-3 runtime bound |
| non-finite numbers | forbidden everywhere | existing f64 rule |
| unknown fields/ops/versions | reject | ADR-0024 / schema fail-closed |
| shape/data mismatch | reject | no implicit reshape/pad/broadcast |
| integer overflow in shape product | reject | fail closed |

Runtime budget: the library-layer sliding-window mean/sum operations reject before slicing or summing when `window_count * window` exceeds 20,000,000 element visits. Output-cell limits are checked separately. This deterministic ceiling prevents a valid but highly overlapping window request from causing unbounded repeated work; callers cannot raise it.

## 6. Determinism and conformance expectations

- Pure deterministic tier only. Same inputs + same op/version => same outputs.
- No seeded randomness in this slice. (Seeded stream sampling would require an explicit seed argument and determinism note, deferred.)
- Future conformance vectors MUST include: valid rank-1/2 descriptors, shape/product mismatch, non-finite rejection, zero/negative dim rejection, rank overflow, window bounds, unknown op/version rejection, and OBS extraction path rejection.
- Cross-backend agreement (interpreter/Python backend/WASM where supported) is required before any op is marked stable; unsupported backends must report unsupported/fail closed, never guess.

## 7. Relationship to existing surfaces

- `f64[]` remains valid and is the rank-1 carrier. This contract does not break existing ops.
- Existing flat matrix convention (`matrix:f64[]` + `columns:i32` in scan ops) is compatible with rank-2 row-major shape `[rows, columns]`.
- `NOVA-OBS-ARCHIVE/0.1` remains data interchange only. This contract defines how a numeric series *may* be described/extracted; S4-2 would define executable conversion.
- S4-2 (executable archives) depends on this contract. S4-3 (replay) depends on S4-2.

## 8. Open questions (not decided here)

- Final NOVA-IR type name for shaped tensors (`tensor<f64, shape>` as in v0.1 draft, or a concrete v1 encoding).
- Shape argument encoding (dedicated type vs integer array) for reshape/window ops.
- Whether stream windows return `f64[]` or a typed tensor descriptor.
- Higher ranks / strides / views / broadcasting (explicitly deferred).
- Dtypes beyond `f64` (ADR-0016 staged expansion).
- Units/uncertainty metadata attachment (library-layer per ADR-0016).


## 9. Implemented X-3 data-boundary slice

`nova.tensor.validate_descriptor` enforces the descriptor's closed field set, f64 finite-only values, rank 1–4, exact shape/data cell count, optional row-major order, bounded semantics metadata, and source provenance shape. `nova.tensor.extract_numeric_path` accepts a validated OBS archive object, resolves a caller-supplied path only beneath `raw` or `measurements`, checks the expected shape, flattens row-major values, and returns a validated descriptor carrying the source record ID and path. It does not infer units, normalize values, or treat provenance as authenticity.

The implementation is deliberately not a Core operation registry, archive-to-graph compiler, or replay engine. Those remain S4-2/S4-3 work. Unsupported execution semantics remain fail-closed.

<div dir="rtl" lang="ar">

## 9. شريحة حد البيانات المنفذة في X-3

تفرض `nova.tensor.validate_descriptor` مجموعة الحقول المغلقة، وقيم f64 المنتهية فقط، ورتبة من 1 إلى 4، والتطابق الدقيق بين حاصل ضرب الأبعاد وعدد القيم، وترتيب الصفوف، وحدود البيانات الوصفية والمصدر. وتقبل `nova.tensor.extract_numeric_path` كائن أرشيف OBS تم التحقق منه، وتحل المسار الذي يحدده المستدعي داخل `raw` أو `measurements` فقط، وتتحقق من الأبعاد المتوقعة، ثم تفرد القيم بترتيب الصفوف وتعيد واصفًا يحمل معرّف السجل ومسار المصدر. لا تستنتج الوحدة ولا تطبّع القيم ولا تعتبر بيانات المصدر إثباتًا للأصالة.

هذا التنفيذ ليس تسجيلًا لعمليات Core ولا مترجمًا للأرشيف إلى رسم قابل للتنفيذ ولا محرك إعادة تشغيل. تظل هذه أعمال S4-2 وS4-3. وتظل دلالات التنفيذ غير المدعومة مرفوضة بوضوح.

</div>
