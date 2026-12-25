# S1-4 Contract Spec: Lists, Strings, Bytes (Deterministic Text)

**Slice:** S1-4 (collections/strings/bytes, deterministic text) — contract/spec-first only.  
**Status:** PROPOSED (spec slice). No implementation in this change.  
**Date:** 2026-12-25  
**Builds on:** NOVA-ADR-0016 (C3, ACCEPTED-EXPERIMENTAL), NOVA-ADR-0020 (C7), NOVA-ADR-0021 (C8), NOVA-ADR-0022 (C9), NOVA-ADR-0023 (C10), NOVA-ADR-0024 (C11).

## 1. Purpose

Define the minimal deterministic contract for the first collections/text value families: `str` (Unicode strings), `bytes`, and `list<T>`. This document is a spec-first slice: it constrains future implementation and conformance fixtures but does not add runtime types, ops, or syntax.

## 2. Current baseline (origin/main, factual)

- Core value/input/constant types in the reference runtime are limited to `bool`, `i32`, `i64`, `u32/u64` (constants), `f32/f64` (constants), `f64`, and `f64[]` (`INPUT_TYPES`/`VALUE_TYPES`/`CONSTANT_TYPES` in `src/nova/core.py`).
- `f64[]` is a typed numeric array, not a general list type.
- There is no `str` type, no `bytes` type, no general `list<T>`, and no string/bytes literal surface in NOVA Text.
- ADR-0016 (C3) direction: staged type expansion plus Unicode strings, with an exported versioned Arabic normalization operation and fixtures; units/uncertainty remain a library layer.

This slice does **not** claim those types are implemented.

## 3. Cross-cutting deterministic contract

These rules apply to all types in this slice.

1. **Immutability.** String, bytes, and list values are immutable values (C7). No in-place mutation.
2. **Determinism tier.** Core equality/length/index/slice/normalization operations defined here are pure and deterministic (C10). They must not depend on locale, host environment, wall clock, filesystem, network, or ambient authority.
3. **No silent coercion.** `str`, `bytes`, and `list<T>` are distinct types. No implicit conversion between them, and no implicit conversion to/from numeric/boolean types.
4. **Fail closed.** Unknown type, unknown op/version, malformed literal/encoding, out-of-bounds index, length overflow, unsupported normalization version, or invalid conversion is a validation or runtime error as specified; never silent truncation, sentinel, or guessed meaning (ADR-0004 invariant).
5. **Explicit limits.** Construction and operations are bounded by validation/execution limits and budgets (C9). Any limit breach fails closed.
6. **Versioned semantics.** Any operation whose result depends on an external standard/versioned mapping (notably Unicode normalization) must name the version in the operation contract and have pinned fixtures/oracles.

## 4. Strings (`str`) — already-minimal contract (C3)

### 4.1 Semantic model

- `str` is a Unicode string value.
- The semantic model is an immutable sequence of Unicode scalar values (code points). It is not a byte buffer and not a UTF-16 code-unit sequence.
- Internal representation is an implementation detail; observable behavior is defined by this contract.

### 4.2 Minimal allowed core surface

The minimal C3-aligned string surface is:

- **Type identity:** `str` (name subject to C3 naming confirmation; see BLOCKED).
- **Exact equality:** `str.eq` (name illustrative; registry name/version BLOCKED on C11) compares code-point sequences exactly. Equal only when same length and same code-point sequence.
- **Versioned Arabic normalization:** exported pure operation identified in planning as `str.normalize.arabic_1` (spelling/name MUST be confirmed by C3 decision record before implementation). The operation accepts a `str` and returns a `str`. Its mapping is fixed by a versioned fixture set and an independent Unicode/oracle review process.

This is intentionally minimal. "Already-minimal" means no additional string operations are required for S1-4 acceptance beyond the type contract, exact equality, and the versioned Arabic normalization operation named by C3.

### 4.3 Explicit non-semantics (not implied)

- No implicit Unicode normalization on equality, construction, or comparison.
- No locale/collation ordering, case folding, title casing, grapheme segmentation, word breaking, or regex in Core.
- No implicit encoding/decoding to bytes.
- No indexing/slicing contract is implied by this slice.

### 4.4 Fail-closed rules (strings)

- Invalid Unicode scalar value / malformed text literal: fail closed.
- Unknown normalization op/version (including any version other than the pinned approved version): fail closed.
- Any normalization input not representable as valid `str`: fail closed.
- Missing/ambiguous fixture-oracle mapping for a pinned normalization version blocks implementation (cannot guess).

## 5. Bytes (`bytes`) — minimal deterministic contract

### 5.1 Semantic model

- `bytes` is an immutable sequence of bytes.
- Each element is an unsigned integer in `0..255`.
- `bytes` is not `str`; text meaning requires an explicit, versioned conversion contract.

### 5.2 Minimal candidate operations (spec-only)

The minimal deterministic operation set for a future implementation slice is:

| Candidate op (illustrative name) | Determinism | Contract |
|---|---|---|
| `bytes.len` | pure | Returns element count as an integer type chosen by C3/C11. |
| `bytes.get` | pure | Returns byte value at explicit index; bounds checked. |
| `bytes.eq` | pure | Exact length + bytewise equality. |
| `bytes.slice` | pure | Returns a new bytes value for an explicit half-open range; bounds checked. |
| `bytes.concat` | pure | Returns a new bytes value; result length limit checked. |

Operation names, IDs, versions, and result types are **BLOCKED** pending C11 registry decision and C3 type decisions.

### 5.3 Construction and conversion

- Construction from explicit byte literals/constants is allowed only when the literal surface is specified and validated.
- Text-to-bytes / bytes-to-text conversion is **not** implicit. Any explicit conversion must name encoding, error policy, and version/determinism tier.
- Pure UTF-8 encode/decode may be eligible as pure deterministic ops if fully specified (BLOCKED on C3). Host/filesystem/network byte sources are effectful and require capability/authority rules (C8).

### 5.4 Fail-closed rules (bytes)

- Byte value outside `0..255`: fail closed.
- Index/range out of bounds: fail closed.
- Length or cell budget exceeded: fail closed.
- Unknown encoding/conversion version or unsupported error policy: fail closed.
- Invalid byte sequence for a strict decode operation: fail closed (no replacement unless an explicit, versioned, lossy conversion op is separately decided).
- No implicit truncation or wraparound.

## 6. Lists (`list<T>`) — minimal deterministic contract

### 6.1 Semantic model

- `list<T>` is an immutable ordered sequence of elements of a single declared element type `T`.
- For the minimal v1 contract, lists are homogeneous. Heterogeneous tuples/records/unions are separate C3 concerns.
- `list<T>` is distinct from `f64[]`; `f64[]` remains a specialized numeric array unless/until C3 explicitly unifies them.

### 6.2 Minimal candidate operations (spec-only)

| Candidate op (illustrative name) | Determinism | Contract |
|---|---|---|
| `list.len` | pure | Returns element count as an integer type chosen by C3/C11. |
| `list.get` | pure | Returns element at explicit index; bounds checked. |
| `list.eq` | pure | Length equality then element-wise equality using `T` equality; fails closed if `T` has no defined equality. |
| `list.append` | pure | Returns a new list with one appended element; input list unchanged. |
| `list.slice` | pure | Returns a new list for an explicit half-open range; bounds checked. |
| `list.concat` | pure | Returns a new list; result length limit checked. |

Operation names, IDs, versions, generic/type-parameter syntax, and result types are **BLOCKED** pending C3/C11 decisions.

### 6.3 Fail-closed rules (lists)

- Element type mismatch: fail closed.
- Index/range out of bounds: fail closed.
- Negative index is invalid unless a future C3 decision explicitly defines it; default is fail closed.
- Length/cell/work budget exceeded: fail closed.
- Equality on unsupported element type: fail closed.
- No implicit flattening, broadcasting, or coercion.

## 7. Limits and resource rules

- All sizes are explicit and bounded. Candidate limits must align with existing limit/budget model (`Limits`, `Budget`) and C9.
- `bytes` length and `list` length count toward memory/cell accounting in the same spirit as array cells (`Budget.max_cells`); exact accounting rule is BLOCKED pending implementation decision but must be deterministic and fail closed.
- Validation-time limits (max literal size, max constant size, max node/text expansion) must reject oversized values before expensive work where feasible.
- Execution-time budget exhaustion fails closed with an error; it is never reported as a successful result.

## 8. Conformance / fixture requirements (for future implementation)

Before implementation is accepted:

1. Golden fixtures for `str` equality and `str.normalize.arabic_1` (versioned, including negative fixtures) reviewed against an independent Unicode oracle.
2. Boundary fixtures for empty string/bytes/list, max-size limit, out-of-bounds, invalid element/byte, and unknown version/op.
3. Cross-implementation agreement vectors (C13) for all pure operations.
4. No-silent-coercion negative fixtures (`str` vs `bytes`, `list<T>` vs `f64[]`, element type mismatch).
5. Determinism/reproducibility evidence for pure ops (C10).

## 9. BLOCKED / needs decision

| Item | Blocked by | Notes |
|---|---|---|
| Canonical `str` type name/ID in Core registry | C3, C11 | ADR-0016 accepts Unicode strings direction; concrete Core type name/registry entry not yet implemented. |
| `str.normalize.arabic_1` canonical spelling/name/version binding | C3 | Planning context uses `str/aribic_1`; canonical identifier must be confirmed by decision record before implementation. |
| Unicode normalization fixture set and independent oracle selection | C3 | Required by ADR-0016 validation. |
| String indexing/slicing/grapheme model | C3 | Code point vs grapheme vs byte is a semantic decision; no default implied. |
| String literal syntax and escaping in NOVA Text / canonical JSON encoding | C3, C1 | No string literal exists in current text parser. |
| `bytes` type name/ID and literal/constructor surface | C3, C11 | Spec-only here. |
| `list<T>` generic/type-parameter syntax and registry encoding | C3, C11 | Spec-only here. |
| Operation names/versions for bytes/list/str.eq | C11 | Illustrative names in this doc are non-normative until registered. |
| Length/index integer type (`i32`/`u64`/other) | C3 | Must be consistent with Core numeric model. |
| Max length / max cell accounting details for bytes/list/str | C9, C3 | Must align with Budget/Limits and fail closed. |
| Pure UTF-8 encode/decode contract (if added) | C3 | Needs encoding/error-policy/versioned fixtures. |
| Any effectful byte source/sink (file/network/process) | C8 | Requires capability/authority lifecycle; out of this pure slice. |
| Binary canonical serialization impact | C1 | Deferred by ADR-0014; affects bytes/string canonical encoding decisions. |

## 10. Out of scope

- Implementing str/bytes/list in `src/nova/*`.
- NOVA Text syntax changes.
- Maps/sets, iterators, regex, formatting, locale/collation, grapheme APIs.
- Mutable collections, references, borrowing.
- Effectful IO for text/bytes.
- Units/uncertainty primitives (explicitly library layer per ADR-0016).
