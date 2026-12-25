# S1-4 Contract Spec: Lists, Strings, Bytes (Deterministic Text)

**Slice:** S1-4 (collections/strings/bytes, deterministic text) - contract/spec-first only.  
**Status:** PROPOSED (spec slice). No bytes/list implementation in this change.  
**Date:** 2026-12-25  
**Builds on:** NOVA-ADR-0016 (C3, ACCEPTED-EXPERIMENTAL), NOVA-ADR-0020 (C7), NOVA-ADR-0021 (C8), NOVA-ADR-0022 (C9), NOVA-ADR-0023 (C10), NOVA-ADR-0024 (C11).

## 1. Purpose

Define the minimal deterministic contract for the first collections/text value families: `str` (Unicode strings, already minimally implemented), `bytes` (proposed), and `list<T>` (proposed). This document is a spec-first slice: it records the shipped `str` baseline and constrains future bytes/list implementation and conformance fixtures. It does not add runtime types, ops, or syntax.

## 2. Current baseline (origin/main, factual)

- Core value/input/constant types in the reference runtime currently include `bool`, `i32`, `i64`, `u64`, `f64`, `f64[]`, and `str` (`INPUT_TYPES`/`VALUE_TYPES` in `src/nova/core.py` on main after S1-2/S1-3 slices).
- `f64[]` is a typed numeric array, not a general list type.
- `str` is already implemented as a minimal Unicode string type (S1-2, merged PR #144): `core.str.eq` and versioned `core.str.normalize_arabic.arabic_1` (`ARABIC_NORMALIZATION_FORM='arabic_1'`), with fail-closed WASM/browser-verifier unsupported behavior for str execution.
- There is still no `bytes` type, no general `list<T>`, and no bytes/list literal surface in NOVA Text.
- ADR-0016 (C3) direction: staged type expansion plus Unicode strings, with an exported versioned Arabic normalization operation and fixtures; units/uncertainty remain a library layer.

This slice records the existing `str` baseline and defines proposed/blocked contract for `bytes`/`list<T>` (and only genuinely undecided string extensions). It does **not** claim `bytes`/`list<T>` or broader string operations are implemented.

## 3. Cross-cutting deterministic contract

These rules apply to all types in this slice.

1. **Immutability.** String, bytes, and list values are immutable values (C7). No in-place mutation.
2. **Determinism tier.** Core equality/length/index/slice/normalization operations defined here are pure and deterministic (C10). They must not depend on locale, host environment, wall clock, filesystem, network, or ambient authority.
3. **No silent coercion.** `str`, `bytes`, and `list<T>` are distinct types. No implicit conversion between them, and no implicit conversion to/from numeric/boolean types.
4. **Fail closed.** Unknown type, unknown op/version, malformed literal/encoding, out-of-bounds index, length overflow, unsupported normalization version, or invalid conversion is a validation or runtime error as specified; never silent truncation, sentinel, or guessed meaning (ADR-0004 invariant).
5. **Explicit limits.** Construction and operations are bounded by validation/execution limits and budgets (C9). Any limit breach fails closed.
6. **Versioned semantics.** Any operation whose result depends on an external standard/versioned mapping (notably Unicode normalization) must name the version in the operation contract and have pinned fixtures/oracles.

## 4. Strings (`str`) - implemented minimal baseline (C3/S1-2)

### 4.1 Semantic model (implemented)

- `str` is a Unicode string value.
- The semantic model is an immutable sequence of Unicode scalar values (code points). It is not a byte buffer and not a UTF-16 code-unit sequence.
- Internal representation is an implementation detail; observable behavior is defined by this contract.

### 4.2 Implemented minimal core surface

The minimal C3-aligned string surface already implemented on main is:

- **Type identity:** `str`.
- **Exact equality:** `core.str.eq` compares code-point sequences exactly. Equal only when same length and same code-point sequence.
- **Versioned Arabic normalization:** `core.str.normalize_arabic.arabic_1` (form `ARABIC_NORMALIZATION_FORM='arabic_1'`) accepts a `str` and returns a `str`. Its mapping is fixed by code/tests/fixtures for that version.

This is intentionally minimal. No additional string operations are required by this slice beyond the shipped type contract, exact equality, and the versioned Arabic normalization operation.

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

## 5. Bytes (`bytes`) - proposed minimal deterministic contract

### 5.1 Semantic model

- `bytes` is an immutable sequence of bytes.
- Each element is an unsigned integer in `0..255`.
- `bytes` is not `str`; text meaning requires an explicit, versioned conversion contract.

### 5.2 Minimal candidate operations (spec-only, illustrative/non-normative names)

The minimal deterministic operation set for a future implementation slice is:

| Candidate op (illustrative name) | Determinism | Contract |
|---|---|---|
| `bytes.len` | pure | Returns element count as an integer type chosen by C3/C11. |
| `bytes.get` | pure | Returns byte value at explicit index; bounds checked. |
| `bytes.eq` | pure | Exact length + bytewise equality. |
| `bytes.slice` | pure | Returns a new bytes value for an explicit half-open range; bounds checked. |
| `bytes.concat` | pure | Returns a new bytes value; result length limit checked. |

Operation names, IDs, versions, and result types are **BLOCKED** pending C11 registry decision and C3 type decisions. No bytes op names are registered in runtime.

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

## 6. Lists (`list<T>`) - proposed minimal deterministic contract

### 6.1 Semantic model

- `list<T>` is an immutable ordered sequence of elements of a single declared element type `T`.
- For the minimal v1 contract, lists are homogeneous. Heterogeneous tuples/records/unions are separate C3 concerns.
- `list<T>` is distinct from `f64[]`; `f64[]` remains a specialized numeric array unless/until C3 explicitly unifies them.

### 6.2 Minimal candidate operations (spec-only, illustrative/non-normative names)

| Candidate op (illustrative name) | Determinism | Contract |
|---|---|---|
| `list.len` | pure | Returns element count as an integer type chosen by C3/C11. |
| `list.get` | pure | Returns element at explicit index; bounds checked. |
| `list.eq` | pure | Length equality then element-wise equality using `T` equality; fails closed if `T` has no defined equality. |
| `list.append` | pure | Returns a new list with one appended element; input list unchanged. |
| `list.slice` | pure | Returns a new list for an explicit half-open range; bounds checked. |
| `list.concat` | pure | Returns a new list; result length limit checked. |

Operation names, IDs, versions, generic/type-parameter syntax, and result types are **BLOCKED** pending C3/C11 decisions. No list op names are registered in runtime.

### 6.3 Limits and budgets

- List length and per-element cost count toward explicit limits/cell budgets (C9). Exact accounting is BLOCKED pending C9/C3 decision.
- Nested lists (if allowed) count total cells/nodes, not only top-level length.
- Exceeding any limit fails closed before returning a partial oversized value.

### 6.4 Fail-closed rules (lists)

- Element type mismatch: fail closed.
- Index/range out of bounds: fail closed.
- Unknown `T`, unknown equality for `T`, or unsupported generic form: fail closed.
- Length/cell budget exceeded: fail closed.
- No implicit element coercion.

## 7. BLOCKED decisions (must not be guessed)

| Topic | Why blocked | Needed before implementation |
|---|---|---|
| Canonical bytes/list type names/IDs (`bytes` vs `u8[]`/`byte[]`; generic list spelling) | C3 type-universe naming is experimental, not frozen | C3 decision recorded as frozen/reviewed naming contract |
| Operation names/versions for bytes/list candidate ops | C11 requires versioned registration/stability | C11 registry naming/compatibility decision |
| `str` indexing model (code point vs grapheme vs byte; if ever added) | C3 leaves representation/indexing details open | C3 decision + conformance fixtures |
| `str` literal/text syntax and canonical JSON representation rules for any new forms | Core Text/JSON/IR surfaces need explicit encoding rules | C1/C3 syntax decision + parser/validator tests |
| Explicit string<->bytes encoding/decoding operations (UTF-8, error policy) | Pure conversion is plausible but not specified | C3/C10 decision, exact error policy, fixtures |
| `list<T>` generic parameter syntax and type-checking rules | No generic type syntax in Core v0.1 | C3/C11 type-system decision |
| `list`/`bytes` max length and cell-budget accounting | C9 budgets are experimental; limits not frozen | C9 limit decision + tests |
| Any effectful byte source/sink (`File.Read`/`Audio.Read` payload as bytes) | Requires capability/authority lifecycle and resource bounds | C8/C9 + S3-2 contract/implementation |

## 8. Acceptance / evidence for this spec slice

This slice is acceptable only as a contract draft when:

- The doc states deterministic/fail-closed rules for `str`, `bytes`, and `list<T>`.
- The doc records the shipped `str` baseline and marks bytes/list/undecided extensions as blocked/proposed.
- The doc does not claim runtime implementation for bytes/list.
- Tests assert the spec exists and contains the required contract markers.

Implementation acceptance (future, separate slices) requires: versioned type/op registration, parser/validator/runtime support, conformance fixtures (valid/invalid), differential/property tests where applicable, support-matrix/docs updates, and no weakening of existing tests.

## 9. Out of scope

- Runtime implementation of `bytes`/`list<T>`.
- Any broader string stdlib beyond already-shipped `core.str.eq` and `core.str.normalize_arabic.arabic_1`.
- Mutable collections, iterators, borrowing/ownership changes.
- Filesystem/audio effects (S3-2) except as blocked dependency notes.
- OBS/MDM1.org contract changes.
