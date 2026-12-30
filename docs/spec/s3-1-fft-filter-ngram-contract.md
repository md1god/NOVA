# S3-1 FFT/filter and n-gram/frequency contract (partial text-frequency implementation)

**Status:** Partial implementation (2026-12-30). The text token and n-gram frequency subset in section 4 is implemented in the validator, reference interpreter and compiled-Python backend. FFT/IFFT/FIR filters and audio frequency decoding remain reserved and unimplemented.
**Scope:** Contract for signal FFT/filter operations and text n-gram/frequency operations, grounded in existing NOVA ADRs and numeric/OBS contracts. Audio is in scope only as numeric signal input to the FFT/filter path via the X-3/OBS boundary; no audio semantic decoding and no audio n-gram/frequency decoding contract is defined here.
**Depends on (normative context):**
- ADR-0016 (C3 type universe and conversions, ACCEPTED-EXPERIMENTAL)
- ADR-0023 (C10 determinism and reproducibility tiers, ACCEPTED-EXPERIMENTAL)
- ADR-0024 (C11 operation registry and versioning, ACCEPTED-EXPERIMENTAL)
- ADR-0028 (transcendental functions stay outside the core, ACCEPTED-EXPERIMENTAL)
- `docs/spec/typed-stream-tensor-contract.md` (X-3 typed stream/tensor contract, draft; `f64[]` rank-1 carrier, `nova.tensor-descriptor/0.1`, fail-closed limits)
- Existing NOVA-OBS boundary (`NOVA-OBS-ARCHIVE/0.1`, `docs/explorer-integration.md`) and existing numeric `f64[]` surface (`src/nova/numeric.py`, NOVA-IR v0.1 f64 contract)

Signal FFT/filter names remain reserved and have no executable version. The text-frequency subset is now registered and executable as described in section 4; this does not add a generic map/list Core type or satisfy the signal/audio portions of S3-1.

## 1. Safety boundaries (non-overclaim)

- No implementation is implied for reserved signal operations. Any unknown/undeclared operation name or version MUST fail closed (ADR-0024 / C11).
- No numeric payload carries universal semantic meaning by itself. Signal samples, spectra, filter coefficients, token counts, and n-gram frequencies are typed data; meaning comes only from declared source/units/labels/provenance contract.
- No silent coercion, truncation, normalization, NaN/Inf substitution, implicit dtype/rank conversion, implicit padding, or implicit windowing.
- Determinism is classified per ADR-0023 (C10). The text-frequency operations in section 4 have a pinned tokenizer/normalizer, ordered output and explicit resource limits. Signal operations remain reserved until their algorithm/version, rounding/accuracy contract and limits are fixed; they MUST NOT be described as stable runtime behavior.
- OBS compatibility is read-only and fail-closed. `NOVA-OBS-ARCHIVE/0.1` remains data interchange; extraction/validation boundaries from X-3 apply. No archive mutation, no partial results.
- No filesystem/network/model access. No ambient authority.

## 2. Common contract rules

### 2.1 Types and carriers (C3 / existing contracts)

- Numeric signal inputs/outputs use finite `f64` / `f64[]` carriers as defined by existing numeric rules and X-3 (`dtype f64`, finite only; NaN/+Inf/-Inf invalid).
- Shape-aware values, when needed, MUST use the X-3 `nova.tensor-descriptor/0.1` contract (`shape`, row-major, `max_tensor_cells` fail-closed) or an explicitly versioned future descriptor; no ad-hoc shape encoding.
- Text inputs for n-gram/frequency operations use the existing `str` scalar (`core.str.eq` and `core.str.normalize_arabic.arabic_1`) and the explicit `whitespace_1` tokenizer/`nova.text-frequency/0.1` JSON-string result contract in section 4. The remaining type gap is a generic Core list/map or typed frequency-result container; it is not a blocker for this JSON-string slice.
- Complex numbers are not a NOVA Core primitive type in this slice. Any FFT contract that requires complex values MUST declare an explicit representation and is blocked until that representation is versioned.

### 2.2 Limits (fail closed)

| Limit | Rule | Source / note |
|---|---|---|
| `max_tensor_cells` | <= 1,000,000 cells | X-3 / existing array limit alignment |
| `max_array_length` | <= 1,000,000 elements | existing NOVA limit |
| `max_rank` | <= 4 for tensor descriptors | X-3 |
| non-finite `f64` | forbidden | existing numeric/X-3 rule |
| unknown op/version/field | reject | ADR-0024 / schema fail-closed |
| text input | <= 16 MiB UTF-8 before and after normalization | `src/nova/ngram.py`; reject before token processing or serialization |
| text tokens | <= 1,000,000 | `Limits.max_array_length` |
| text-frequency JSON result | <= 64 MiB | streamed JSON encoding; fail closed on `result_bytes` |
| n-gram work | <= 20,000,000 window-token visits | `MAX_TEXT_FREQUENCY_WORK`; reject before window enumeration |
| signal input/output/window | reject when over declared limits | signal-operation limits remain deferred until implementation contract |

Budget interaction for future signal operations: implementations MUST count cells/work under `Budget`/`Limits` and fail closed on exhaustion. The text-frequency operations already enforce the limits above.

## 3. FFT / filter contract (reserved, not implemented)

These names are reserved under ADR-0024 naming/registry rules. They are NOT registered and have no executable version.

| Operation (reserved) | Intended input | Intended output | Contract intent | Status/blocker |
|---|---|---|---|---|
| `core.signal.f64.fft` | `signal:f64[]` (finite real samples) | complex spectrum representation (explicit, versioned) | Forward discrete Fourier transform of a finite real rank-1 signal. Pure target (C10) only after algorithm/rounding/representation is fixed. | **Blocked / not implemented.** Requires complex output representation (C3 type gap), pinned algorithm, float rounding/accuracy contract, and independent oracle vectors. |
| `core.signal.f64.ifft` | complex spectrum representation (explicit, versioned) | `signal:f64[]` or complex representation (explicit) | Inverse discrete Fourier transform. Must declare normalization convention (`1/N` placement) in a future versioned contract. | **Blocked / not implemented.** Same representation/accuracy/oracle blockers as FFT. |
| `core.signal.f64.fir_filter` | `signal:f64[]`, `kernel:f64[]` (finite) | `f64[]` | Finite impulse response linear filter/convolution over finite real samples. Deterministic pure target when boundary mode, length rule, and rounding are explicitly versioned. | **Blocked / not implemented.** Boundary handling (`valid`/`same`/`full` or explicit), output-length limit, and numeric rounding/oracle contract must be fixed before registration. |

### 3.1 FFT/filter-specific constraints

- **transcendental policy (ADR-0028):** FFT twiddle factors are trigonometric (`sin`/`cos`) transcendental functions. Core MUST NOT gain implicit transcendental ops through FFT. Any FFT implementation or library path that relies on transcendental math must follow ADR-0028: versioned library/algorithm, named algorithm, documented accuracy/rounding behavior, and an independent numerical reference; platform `libm` behavior is not a portable contract.
- **No complex primitive claim:** C3/ADR-0016 does not define a complex core type. A future FFT contract must choose an explicit representation (for example interleaved `f64[]` real/imag pairs or `nova.tensor-descriptor/0.1` shape `[n,2]`) and version it; this doc does not freeze that choice.
- **No implicit window/filter design:** window functions (Hann/Hamming/etc.) and IIR filter design often require transcendental or numerically sensitive formulas; they are outside this contract and blocked by ADR-0028/C3/S1-4/types and missing accuracy contracts.
- **OBS/audio compatibility:** numeric audio/measurement series may be sourced only through the X-3 OBS extraction boundary (`NOVA-OBS-ARCHIVE/0.1`, `source.path` under `raw` or `measurements`, finite `f64[]`). OBS data remains evidence/interchange only; no semantic claim.

## 4. N-gram / frequency contract (partial text implementation)

The following two version-1 operations are registered in Core. They are supported by the validator, reference interpreter and compiled-Python backend. Browser, WASM and Native C11 do not implement them and MUST reject/report unsupported.

| Operation | Inputs | Output | Implemented semantics | Limits / boundary |
|---|---|---|---|---|
| `core.text.token.frequency` | `text:str`, `tokenizer:str`, `normalization:str` | `str` containing canonical JSON | Counts tokens produced by `whitespace_1`; punctuation stays within tokens. Entries are sorted by Unicode code-point order. | `none` or explicit `arabic_1`; 16 MiB UTF-8 input, 1,000,000 tokens, 64 MiB serialized result. |
| `core.text.ngram.frequency` | `text:str`, `n:i32`, `tokenizer:str`, `normalization:str` | `str` containing canonical JSON | Counts ordered sliding token windows of length `n`; tuples are sorted lexicographically. If `n` exceeds the token count, entries are empty. | Positive plain integer `n`; same text/token/result caps plus 20,000,000 window-token work units. |

The result uses the closed `nova.text-frequency/0.1` JSON format. It includes kind, `n`, tokenizer and normalization identifiers, and deterministically ordered entries. The result is a JSON string for this experimental slice; there is no general Core map/list value type or typed frequency-result container.

### 4.1 N-gram/frequency-specific constraints

- **Tokenizer contract:** `whitespace_1` uses an explicit pinned Unicode White_Space code-point table; it does not delegate to host `str.split()`, locale rules or host Unicode database classification. Punctuation remains part of the token.
- **Normalization:** `none` preserves input text; `arabic_1` calls the existing versioned Arabic normalizer. Neither mode is implicit, and no case folding is performed.
- **Resource bounds:** input UTF-8 bytes are checked before normalization can allocate a transformed copy, and the normalized output is checked again. Token count is bounded by `Limits.max_array_length`; serialized JSON has its own byte cap; n-gram work counts window-token visits and fails before window enumeration when exceeded.
- **Determinism (C10):** tokens and n-gram tuples are ordered by Unicode code-point/tuple ordering before serialization. JSON uses sorted object keys, fixed separators, UTF-8 characters, and no NaN/Infinity.
- **Count width:** counts are bounded by the 1,000,000-token cap and therefore remain within signed i32 range for this implementation slice; the result still serializes counts as JSON integers inside the versioned string.
- **Backend boundary:** validator/interpreter/compiled-Python only. Browser, WASM and native remain unsupported and are not counted as equivalent implementations.
- **Not fulfilled:** the implementation does not establish a generic text container, maps, token arrays, audio text decoding, or any signal processing. It does not satisfy FFT/filter/audio portions of S3-1.
- **Audio/text boundary:** audio signal spectra require the FFT/filter path below (blocked). No audio semantic decoding or audio n-gram/frequency decoding contract is implemented.
- **OBS compatibility:** if text inputs are ever derived from OBS fields, extraction must be explicit and fail-closed; numeric-only X-3 tensor rules do not apply to strings unless a future contract defines them.
## 5. Dependencies and blockers (explicit)

| Dependency/blocker | Why it blocks | Required before implementation |
|---|---|---|
| **Typed frequency result container (future generalization)** | The implemented slice serializes counts as a versioned JSON string; Core still has no general map/list or typed frequency-result value. | Define a typed result container if future Core consumers need structured values rather than the current explicit JSON-string boundary. |
| **Typed frequency result container (future generalization)** | This implementation bounds counts by the 1,000,000-token cap and serializes them as JSON integers inside the versioned string. Core still has no general typed map/list value. | Define a typed result container only if future Core consumers need structured values rather than the current explicit JSON-string boundary. |
| **transcendental policy (ADR-0028)** | FFT requires trig twiddle factors; window/filter design may require transcendental math. Platform `libm` is non-portable. | Versioned library algorithm, named accuracy/rounding contract, independent numerical reference/oracle vectors. |
| **C3 complex/representation gap (ADR-0016)** | No complex primitive/standard representation for FFT spectra. | Explicit versioned complex representation (or equivalent tensor convention) decided under C3/C11. |
| **C10 determinism/accuracy contract (ADR-0023)** | Float FFT/filter rounding can vary; pure-tier claim requires pinned algorithm and reproducibility evidence. | Determinism tier statement + cross-backend/oracle vectors. |
| **C11 registry/versioning for signal operations (ADR-0024)** | FFT/IFFT/FIR operation names remain reserved and unregistered. The two text-frequency operations are already registered at version 1. | Register future signal operations only after their versioned representation, accuracy and conformance contracts are agreed. |
| **X-3 / S4-2 data path** | Numeric signal extraction/windowing path is contract-only; S4-2 executable conversion is not implemented. | Keep OBS extraction fail-closed; implement S4-2 path separately if needed. |
| **Signal-processing implementation remains outstanding** | FFT/IFFT/FIR/IIR and audio frequency decoding have no runtime handlers. | Implement only after complex representation, transcendental/rounding policy and independent oracle contracts are fixed. |

## 6. Conformance expectations (future only)

Future signal-processing implementation MUST provide:
- golden vectors for FFT/IFFT round-trip and FIR filter outputs with declared rounding/normalization;
- independent numerical reference comparison (not platform-libm identity claim);
- invalid-input rejection tests (non-finite, shape/length mismatch, unknown version/op, oversize);
- expanded text n-gram fixtures for any changed tokenizer/normalizer version; the current regression suite is `tests/test_text_frequency.py`;
- OBS extraction fail-closed tests for non-`raw`/`measurements` paths and malformed inputs.

Text-frequency runtime regressions are in `tests/test_text_frequency.py`, and backend/resource declarations are in `docs/operation-passports.json` plus `docs/support-matrix.md`. No FFT/filter conformance vectors or runtime handlers exist yet.

