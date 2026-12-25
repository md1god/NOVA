# S3-1 FFT/filter and n-gram/frequency operation contract (design/contract only)

**Status:** Design/contract slice only. No runtime implementation; no code implementation. No implementation yet.
**Scope:** reserved contract for signal FFT/filter operations and text n-gram/frequency operations, grounded in existing NOVA ADRs and numeric/OBS contracts. Audio is in scope only as numeric signal input to the FFT/filter path via the X-3/OBS boundary; no audio semantic decoding and no audio n-gram/frequency decoding contract is defined here.
**Depends on (normative context):**
- ADR-0016 (C3 type universe and conversions, ACCEPTED-EXPERIMENTAL)
- ADR-0023 (C10 determinism and reproducibility tiers, ACCEPTED-EXPERIMENTAL)
- ADR-0024 (C11 operation registry and versioning, ACCEPTED-EXPERIMENTAL)
- ADR-0028 (transcendental functions stay outside the core, ACCEPTED-EXPERIMENTAL)
- `docs/spec/typed-stream-tensor-contract.md` (X-3 typed stream/tensor contract, draft; `f64[]` rank-1 carrier, `nova.tensor-descriptor/0.1`, fail-closed limits)
- Existing NOVA-OBS boundary (`NOVA-OBS-ARCHIVE/0.1`, `docs/explorer-integration.md`) and existing numeric `f64[]` surface (`src/nova/numeric.py`, NOVA-IR v0.1 f64 contract)

This document reserves names and states constraints/blockers only. It does not add opcodes, registry entries, runtime handlers, schemas, parsers, or executable behavior.

## 1. Safety boundaries (non-overclaim)

- No implementation is implied. Any unknown/undeclared operation name or version MUST fail closed (ADR-0024 / C11).
- No numeric payload carries universal semantic meaning by itself. Signal samples, spectra, filter coefficients, token counts, and n-gram frequencies are typed data; meaning comes only from declared source/units/labels/provenance contract.
- No silent coercion, truncation, normalization, NaN/Inf substitution, implicit dtype/rank conversion, implicit padding, or implicit windowing.
- Determinism is classified per ADR-0023 (C10). Operations in this contract are **targeted as pure** only when inputs, algorithm/version, rounding/accuracy contract, and limits are fully specified; until then they remain reserved/unimplemented and MUST NOT be described as stable/deterministic runtime behavior.
- OBS compatibility is read-only and fail-closed. `NOVA-OBS-ARCHIVE/0.1` remains data interchange; extraction/validation boundaries from X-3 apply. No archive mutation, no partial results.
- No filesystem/network/model access. No ambient authority.

## 2. Common contract rules

### 2.1 Types and carriers (C3 / existing contracts)

- Numeric signal inputs/outputs use finite `f64` / `f64[]` carriers as defined by existing numeric rules and X-3 (`dtype f64`, finite only; NaN/+Inf/-Inf invalid).
- Shape-aware values, when needed, MUST use the X-3 `nova.tensor-descriptor/0.1` contract (`shape`, row-major, `max_tensor_cells` fail-closed) or an explicitly versioned future descriptor; no ad-hoc shape encoding.
- Text inputs for n-gram/frequency operations require an explicit token/text representation. S1-2 already provides a `str` scalar on main (`core.str.eq` and versioned `core.str.normalize_arabic.arabic_1`), but there is no frozen tokenization contract, no string/container map result type, and no frequency-result contract for these ops. The blocker is missing tokenization/container/map/frequency-result contract (S1-4/types + C3 decisions), not absence of any string scalar (see section 5).
- Complex numbers are not a NOVA Core primitive type in this slice. Any FFT contract that requires complex values MUST declare an explicit representation and is blocked until that representation is versioned.

### 2.2 Limits (fail closed)

| Limit | Rule | Source / note |
|---|---|---|
| `max_tensor_cells` | <= 1,000,000 cells | X-3 / existing array limit alignment |
| `max_array_length` | <= 1,000,000 elements | existing NOVA limit |
| `max_rank` | <= 4 for tensor descriptors | X-3 |
| non-finite `f64` | forbidden | existing numeric/X-3 rule |
| unknown op/version/field | reject | ADR-0024 / schema fail-closed |
| oversized input/output/window/ngram | reject before execution | fail closed; concrete op limits deferred to implementation contract |

Budget interaction (future implementation only): implementations MUST count cells/work under `Budget`/`Limits` and fail closed on exhaustion.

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

## 4. N-gram / frequency contract (reserved, not implemented)

These names are reserved under ADR-0024 naming/registry rules. They are NOT registered and have no executable version.

| Operation (reserved) | Intended input | Intended output | Contract intent | Status/blocker |
|---|---|---|---|---|
| `core.text.token.frequency` | token sequence (explicit string/token type) | frequency map/count structure (explicit versioned type) | Deterministic token frequency counting for a declared tokenization/version. | **Blocked / not implemented.** Depends on S1-4/types + C3 decisions (tokenization/container/result contract), Unicode normalization/version policy (C3/ADR-0016), and deterministic count integer width + ordering/serialization contract. |
| `core.text.ngram.frequency` | token sequence (explicit string/token type), `n` (positive integer) | n-gram frequency map/count structure (explicit versioned type) | Deterministic n-gram frequency counting over a declared token stream. | **Blocked / not implemented.** Depends on S1-4/types + C3 decisions, tokenization boundary contract, Unicode normalization/version policy (C3), and deterministic count integer width + container ordering/serialization contract. |

### 4.1 N-gram/frequency-specific constraints

- **S1-2 baseline (existing):** `str` scalar already exists on main (`core.str.eq` and versioned `core.str.normalize_arabic.arabic_1`, S1-2/#144). This does not provide tokenization, token streams, n-gram windows, or frequency-count result containers.
- **S1-4/types dependency:** text/token operations require frozen tokenization and container/map/frequency-result contracts not yet available in this slice. The blocker is missing tokenization/container/map/frequency-result contract (S1-4/types + C3 decisions), not absence of any string scalar. No ad-hoc string encoding is assumed.
- **Unicode/text policy (C3):** any text normalization must use an exported, versioned Unicode/Arabic normalization operation/fixture policy as required by ADR-0016; no implicit locale/platform normalization.
- **Determinism (C10):** frequency counting is pure/deterministic only when tokenization, normalization version, case/fold rules, n-gram boundary rules, and output ordering/serialization are explicitly fixed. Unspecified ordering (e.g., hash-map iteration) MUST NOT leak into observable output.
- **Audio/text boundary:** "audio frequency statistics" in roadmap text is not satisfied by this contract. Audio signal spectra require the FFT/filter path above (blocked). Text/token frequency requires S1-4/types + C3 decisions. This contract makes no claim of audio semantic decoding and defines no audio n-gram/frequency decoding contract.
- **OBS compatibility:** if n-gram/frequency inputs are derived from OBS text fields, extraction must be explicit and fail-closed; numeric-only tensor extraction rules from X-3 do not apply to strings unless a future contract defines them. OBS `raw`/`measurements` numeric extraction remains the X-3 fail-closed boundary for signal data only.

## 5. Dependencies and blockers (explicit)

| Dependency/blocker | Why it blocks | Required before implementation |
|---|---|---|
| **S1-4/types + C3 decisions (tokenization/container/result)** | `str` scalar exists on main (S1-2: `core.str.eq`, `core.str.normalize_arabic.arabic_1`), but there is no frozen tokenization contract, token/container type, or frequency-result container/map contract for text n-gram/frequency ops. | Land S1-4/C3 decisions for token representation, tokenization boundaries, and versioned result container encoding. |
| **Frequency count/result container type (integer width + deterministic ordering/serialization)** | Frequency counts need an explicit integer width/type and a deterministic result container with defined ordering/serialization; unspecified hash-map iteration or width would leak nondeterminism/ambiguity. | Define versioned count integer type/width, result container shape, key ordering, tie/serialization rules, and overflow/fail-closed behavior. |
| **transcendental policy (ADR-0028)** | FFT requires trig twiddle factors; window/filter design may require transcendental math. Platform `libm` is non-portable. | Versioned library algorithm, named accuracy/rounding contract, independent numerical reference/oracle vectors. |
| **C3 complex/representation gap (ADR-0016)** | No complex primitive/standard representation for FFT spectra. | Explicit versioned complex representation (or equivalent tensor convention) decided under C3/C11. |
| **C10 determinism/accuracy contract (ADR-0023)** | Float FFT/filter rounding can vary; pure-tier claim requires pinned algorithm and reproducibility evidence. | Determinism tier statement + cross-backend/oracle vectors. |
| **C11 registry/versioning (ADR-0024)** | Names are reserved only; no executable version assigned. | Register versioned ops with fail-closed unknown-op behavior and backend capability negotiation. |
| **X-3 / S4-2 data path** | Numeric signal extraction/windowing path is contract-only; S4-2 executable conversion is not implemented. | Keep OBS extraction fail-closed; implement S4-2 path separately if needed. |
| **No implementation yet** | This is a contract-only slice. | No runtime handlers/registry/dispatch/schema/code changes in this slice. |

## 6. Conformance expectations (future only)

Future implementation (not in this slice) MUST provide:
- golden vectors for FFT/IFFT round-trip and FIR filter outputs with declared rounding/normalization;
- independent numerical reference comparison (not platform-libm identity claim);
- invalid-input rejection tests (non-finite, shape/length mismatch, unknown version/op, oversize);
- text n-gram fixtures with versioned Unicode normalization and deterministic output ordering;
- OBS extraction fail-closed tests for non-`raw`/`measurements` paths and malformed inputs.

No conformance vectors or runtime tests are added here because the operations are not implemented.

