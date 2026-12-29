# S3-2 Contract Spec: Capability-Gated `File.Read` / `Audio.Read`

**Slice:** S3-2 (File.Read / Audio.Read design/contract spec) — spec-first only.  
**Status:** PROPOSED (design/contract). No implementation in this change.  
**Date:** 2026-12-25  
**Grounded in:** NOVA-ADR-0021 (C8, ACCEPTED-EXPERIMENTAL), NOVA-ADR-0022 (C9, ACCEPTED-EXPERIMENTAL).  
**Related:** NOVA-ADR-0020 (C7), NOVA-ADR-0023 (C10), NOVA-ADR-0024 (C11), ADR-0004, ADR-0006, S1-4 collections/strings/bytes contract (PR #149, spec-only).

## 1. Purpose

Define the minimal fail-closed contract for future capability-gated file-read and audio-read effects. This document constrains design and conformance expectations; it does **not** implement runtime ops, host adapters, codecs, or OS sandboxing.

## 2. Historical baseline and current implementation status

### 2.1 Historical baseline (document created 2026-12-25)

When this proposal was first written, the repository did not yet have a bytes value type or a File.Read operation. That sentence is a dated implementation snapshot, not a permanent requirement or a statement about later revisions.

### 2.2 Current main baseline (2026-12-29)

- The Core value universe includes `bytes`; byte constants and outputs are bounded by the configured array-length limit.
- A narrow File.Read slice is implemented as `core.file.read.bytes` with the explicit `File.Read` authority. The graph declaration requests authority but grants nothing; a host must supply a matching `Capability` with an absolute scope-root.
- The current adapter rejects absolute paths, lexical traversal, NULs, symlink components/escapes and non-regular files; reads are bounded by `max_bytes` and `Limits.max_array_length`.
- Implementation evidence: `src/nova/files.py`, `src/nova/core.py`, `src/nova/pybackend.py`, `src/nova/cli.py`; tests: `tests/test_file_audio_effects.py` and `tests/test_effects.py`.
- This is a partial File.Read slice. It does not implement Audio.Read, audio-device access, codecs, a long-lived stream handle, expiry, delegation, quotas, or a frozen C8 scope/expiry wire format.
- Passing the current File.Read checks does not prove race-free filesystem access against a hostile concurrent filesystem actor, nor OS/process sandboxing.

**Current status:** File.Read is implemented in a bounded, scoped experimental slice; Audio.Read remains blocked by unresolved C8 lifecycle and C11 effect-registration decisions. This document remains a proposed contract, not a frozen Core v1 specification.

## 3. Grounding: C8 authority lifecycle (ADR-0021)

C8 requires explicit host-granted capabilities with scope, expiry, revocation, delegation rules, ordering, and partial-effect reporting. Source declarations never grant authority.

Applied to File.Read / Audio.Read:

1. **No ambient access.** A graph/module cannot read files or audio by default. Absence of an explicit matching grant means no access.
2. **Declaration is not authority.** A graph `capabilities` entry (or future equivalent declaration) only names requested authority; the host decides whether to grant it.
3. **Explicit grant required at execution.** Every File.Read/Audio.Read effect requires a runtime grant whose authority exactly matches the op contract. Missing grant fails closed before effect execution.
4. **Scope-bound.** Grants must be least-privilege and scope-limited (e.g., specific root/path selector, media source selector, or opaque handle scope). A grant for one scope must not authorize another.
5. **Expiry.** Grants may be time/step/use-limited by host policy. Expired grant fails closed.
6. **Revocation.** Revoked grant fails closed. Revocation check occurs before each effectful read; revocation races must not produce an authorized read after revocation is observed by the host boundary.
7. **Delegation.** Delegation is deny-by-default. Any delegated grant must be equal or narrower in authority/scope/lifetime and auditable; widening delegation is forbidden.
8. **Ordering.** Conflicting effects must be explicitly ordered by dependency; ambiguous ordering is rejected by validation. Consistent with current runtime behavior (`src/nova/core.py`), the conflict criterion is the same declared effect kind within a graph: nodes that both perform the same declared effect kind must have an explicit dependency ordering edge/chain. "Same capability" or "same resource/scope" is not by itself the runtime conflict criterion today; for File.Read/Audio.Read, the effect-kind name(s), any conflict-class mapping (for example same-scope read serialization if required), and whether distinct resources may share or must use separate effect kinds are C11 registration decisions (BLOCKED). Until registered, no effect-kind name or ordering granularity is normative.
9. **Partial-effect reporting.** If a read was partially performed at host boundary (bytes transferred/decoded before failure/cancel), the runtime/receipt must report partial-effect status explicitly; it must not claim success or "no effect" when effect may have occurred.

## 4. Grounding: C9 resources/cancellation (ADR-0022)

C9 requires portable symbolic accounting plus host-enforced CPU/wall/memory limits and safe cancellation points. OS isolation is separate and must not be claimed as language validation.

Applied to File.Read / Audio.Read:

1. **Bounded reads.** Every read has explicit max-byte/max-frame/max-duration/max-item limits selected by contract/call/host policy; unbounded reads are invalid.
2. **Portable accounting.** Steps/work/cells (or future equivalent) must include read cost; byte/frame counts and decode work must be accounted deterministically where modeled.
3. **Host enforcement.** Host adapter enforces real CPU/wall/memory/file-handle/audio-device limits. Portable accounting does not replace host limits.
4. **Safe cancellation points.** Cancellation is checked before starting a read, between bounded chunks/frames, and before exposing result. Cancellation fails closed with explicit cancelled status.
5. **No unbounded buffering.** Implementations must not buffer entire unknown-size inputs when limit is known to be exceeded; over-limit is detected fail-closed.
6. **Resource cleanup.** Open files/streams/decoders/handles are released on success, error, cancellation, and host cleanup paths where possible (C7/C9).
7. **Isolation non-claim.** Passing validation or capability checks does not prove OS/process sandboxing.

### 4.1 Grounding: C7 external-resource handle lifetime/cleanup (ADR-0020)

External file/stream/audio handles are host-managed resources with explicit lifetime. This slice does not define a concrete handle representation.

- **Explicit lifetime.** Handle acquisition/open (if any) is effectful and capability-authorized; no ambient handle creation.
- **Valid-use window.** Creation/open, valid use, and close/release are observable contract points. Use-after-close, use-after-revoke, or use-after-expiry is fail-closed.
- **Cleanup.** Close/release must be attempted on success, error, cancellation, and host-loss/cleanup paths where possible. Unreleased-resource risk must be reported when cleanup cannot be proven; cleanup failure must not silently authorize further reads.
- **Close semantics.** Idempotent close vs explicit double-close diagnosis is **TBD** (contract decision required before implementation).
- **Representation BLOCKED.** Any concrete handle/resource representation (opaque id, typed handle object, host token, stream descriptor) is **BLOCKED / TBD** until C7/C11/runtime representation decisions are made.

## 5. Deterministic boundary

File/audio reading is environment-dependent. The contract therefore defines a strict boundary:

- **Pure/deterministic inside Core:** argument validation, capability presence/scope check, limit/budget checks, deterministic parsing of already-read bytes only when the parse/codec contract is fully versioned and pinned.
- **Environment-dependent / nondeterministic boundary:** actual file system state, file contents at read time, audio device capture/stream state, host clock for wall-timeouts, and host scheduling.
- **Receipt/diagnostic rule (C10):** executions that perform File.Read/Audio.Read must not be labeled fully deterministic. They must record effect tier, capability authority, scope identifier (non-secret), limits, bytes/frames read, cancellation/partial-effect outcome, and enough host/environment facts to avoid overclaim.
- **No hidden ambient inputs.** Host adapter may expose only explicitly requested scoped data; path traversal, parent-directory escape, device-default capture, or undeclared network/object-store redirects are outside contract and fail closed unless separately specified.

## 6. Minimal operation contract (spec-only, non-normative names)

| Candidate op | Capability authority (illustrative) | Input (conceptual) | Output (conceptual) | Notes |
|---|---|---|---|---|
| `file.read.bytes` | `File.Read` | scoped path/handle + explicit max bytes | `bytes` + effect metadata (schema BLOCKED/TBD) | Read bounded bytes from authorized file scope. |
| `audio.read.frames` / `audio.read.bytes` | `Audio.Read` | scoped source/handle + explicit max frames/bytes/duration | `bytes` or future typed audio buffer + metadata (schema BLOCKED/TBD) | Read bounded audio data from authorized source scope. |

The table documents contract shapes only; this specification does not itself implement operations. On current main, `core.file.read.bytes` is registered and implemented as a bounded experimental File.Read slice. Audio.Read operation names, IDs, versions, signatures, result metadata and effect-kind registration remain **BLOCKED-TBD** (C11).

### 6.1 Fail-closed preconditions (both ops)

- Unknown op/version/type/field: reject.
- Missing/mismatched/revoked/expired/out-of-scope capability: reject.
- Undeclared or ambiguous effect ordering: reject at validation.
- Missing/invalid limit parameter (max bytes/frames/duration as required): reject.
- Requested read exceeds configured hard limit: reject.
- Path/source outside granted scope, non-canonical escape, or unsupported scheme: reject.

### 6.2 Runtime fail-closed outcomes

- Host denied read / not found / permission error / unreadable source: explicit error.
- EOF before minimum required bytes/frames (if minimum specified): explicit error; partial data reported only through explicit partial-effect contract.
- Decode/format error (if decode is in scope): explicit error; no guessed bytes/frames.
- Limit exceeded during read: explicit error; no silent truncation.
- Cancellation observed: explicit cancelled outcome; no success result.

## 7. Data/handle dependencies

- **Bytes payload:** the Core `bytes` type is implemented and is used by the current `core.file.read.bytes` slice. Byte values are bounded by `Limits.max_array_length`. Audio.Read may reuse raw `bytes` for an initial payload, but typed audio frames and associated metadata remain unspecified.
- **Strings/paths:** `str` exists (S1-2). The current File.Read adapter uses a host-supplied absolute scope root and rejects absolute request paths, traversal, NULs, symlink components/escapes and non-regular files. Any path string handling must not conflict with C3 string/Unicode rules; C3 does not define path canonicalization. This is an implementation-specific bounded policy, not a frozen cross-platform path canonicalization standard; path case-folding, Unicode normalization and provider-specific scope identity remain broader C3/C8 decisions.
- **Runtime handle support:** the current File.Read slice is handle-free at the Core value boundary: the host capability handler performs one bounded read and returns bytes. Core still has no generic opaque long-lived file/stream/audio-device handle type or lifecycle. Such handles are not required for the current one-shot File.Read slice but remain a prerequisite for streaming/device APIs unless they use a separately specified handle-free design.
- **Audio format:** sample format, channels, rate, container/codec, and metadata surface are unspecified; raw-byte read and decoded-frame read are different contracts.

## 8. Security and no-overclaim rules

- No ambient filesystem/audio access.
- No silent fallback to broader scope.
- No claim of sandboxing, kernel isolation, TEE, or side-channel resistance from Core validation alone.
- No claim of determinism for environment-dependent reads.
- No silent partial success.
- No implicit network fetch under file/audio read.
- Secrets (tokens, host paths outside scope, device identifiers) must not leak in diagnostics/receipts beyond minimal audited scope identifiers.

## 9. Conformance requirements (for broader S3-2 completion)

Before Audio.Read or a claim of full S3-2 completion is accepted:

1. Negative fixtures: missing grant, wrong authority, revoked grant, expired grant, out-of-scope path/source, ambiguous ordering, unknown op/field.
2. Limit fixtures: max-bytes/max-frames exceeded, zero/negative/oversized limits, no unbounded default.
3. Cancellation fixtures: cancel before read, during chunked read, after read before result publication; cleanup observed.
4. Partial-effect fixtures: host reports partial transfer/decode then failure; result is not success.
5. Resource cleanup fixtures: handle/stream closed on success/error/cancel.
6. C10 labeling fixtures: receipts/results do not claim pure determinism for real reads.
7. Cross-implementation/host-adapter tests only for deterministic subcomponents (argument validation, scope matching rules, pure decoding fixtures where fully specified).

## 10. BLOCKED / implementation dependencies

| Item | Status | Notes |
|---|---|---|
| `bytes` type/runtime representation | IMPLEMENTED / partial | Core includes `bytes`; bounded `core.file.read.bytes` returns this type. Audio.Read may initially return raw bytes, but typed frame/metadata representation is not defined. |
| `list<T>` / structured metadata containers | BLOCKED / optional | No general `list<T>` type exists. The current one-shot File.Read slice does not require it; multi-frame/audio metadata may need a future versioned container contract. |
| String/path scope model | PARTIAL | `str` exists and the File.Read host adapter enforces a bounded scope-root/path policy. A frozen cross-platform path identity/canonicalization contract and Audio.Read source-scope model remain open. |
| Runtime handle/resource object model | BLOCKED / not needed for current slice | File.Read uses a one-shot host handler and returns bytes; no generic opaque long-lived stream/device handle exists. A handle-free or explicitly typed handle design is needed before streaming/device operations. |
| C11 op registration | PARTIAL | `core.file.read.bytes` is registered in Core for the implemented File.Read slice. Audio.Read operation IDs, signatures and effect kinds remain unregistered. |
| C8 grant scope/expiry/revocation wire format | PARTIAL | File.Read accepts an explicit host grant and scoped absolute root. General expiry/delegation metadata and a stable wire format remain unresolved. Delegation/widening-prevention representation and audit fields (grant source, delegated-by, scope/lifetime narrowing proof or constraint, revocation linkage) are BLOCKED/TBD. |
| C9 cancellation/timeout contract surface | PARTIAL | The runtime has host cancellation callbacks and execution budgets. Audio streaming safe points, timeout policy and partial-transfer reporting are not implemented. |
| Result/effect metadata schema/versioning | BLOCKED / TBD | Normative read-result and partial-effect metadata fields, encoding and schema versioning are not defined; no normative metadata schema is implied by this spec. |
| Host adapter contract (filesystem/audio host) | PARTIAL | A bounded File.Read adapter exists with traversal/NUL/symlink/bounds checks. No Audio.Read adapter or OS/process sandbox guarantee exists. |
| Audio format/codec determinism decision | BLOCKED | Raw bytes versus decoded frames, sample format, channels/rate, codec versions and deterministic decode rules remain undecided. |
| Conformance fixtures / adapters | PARTIAL | `tests/test_file_audio_effects.py` and `tests/test_effects.py` cover the current File.Read slice. Audio.Read fixtures and host adapters do not exist. |

## 11. Out of scope

- Implementing File.Read/Audio.Read in `src/nova/*`.
- Filesystem write/delete/list/watch, network reads, process spawn.
- Audio playback, synthesis, device enumeration, or realtime streaming.
- Codec implementation/selection beyond contract constraints.
- OS sandbox/seatbelt/container policy claims.
- Changes to shared ledgers/roadmaps/README.
