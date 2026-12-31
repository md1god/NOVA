# NOVA ABI and boundary summary (v0.1)

**Document status:** public ABI summary for NOVA v0.1, published 2026-12-31.
It describes the currently versioned host and wire boundaries. It is not a
claim that a complete Core Graph native ABI exists.

## 1. C ABI 0.1 scalar slice

The only currently implemented native ABI is the scalar C11 surface in
`docs/spec/c-abi-0.1.md`:

- header: `native/c/nova_abi.h`;
- implementation: `native/c/nova_abi.c`;
- Python loader: `src/nova/ffi/c_abi.py`;
- active x86-64 Linux validation: `tests/test_ffi_c.py`.

Version encoding is `(major << 16) | minor`; the current value is `0.1`.
Public entry points are `nova_abi_version`, `nova_i32_add_checked`,
`nova_i32_div_checked`, `nova_u64_add_checked`, and `nova_u64_sub_checked`.
Each operation returns a `uint32_t` status and writes through a caller-owned
output pointer. Status values are:

| Value | Name | Rule |
|---:|---|---|
| 0 | `NOVA_STATUS_OK` | Output is valid. |
| 1 | `NOVA_STATUS_INVALID_ARGUMENT` | Required output pointer is null. |
| 2 | `NOVA_STATUS_OVERFLOW` | Signed result does not fit `int32_t`. |
| 3 | `NOVA_STATUS_DIVIDE_BY_ZERO` | Zero divisor, or `INT32_MIN / -1`. |
| 4 | `NOVA_STATUS_UNDERFLOW` | Unsigned subtraction would be negative. |

Calling rules:

1. A loader MUST check `nova_abi_version` matches the expected major/minor
   before calling other entry points.
2. Callers own all input/output storage. The callee MUST NOT retain pointers,
   allocate memory, throw C++ exceptions, or cross the boundary with Python
   objects.
3. On non-zero status the output is unspecified and MUST be ignored.
4. Wrappers MUST validate Python integers (rejecting bools, floats, and values
   outside the fixed-width range) before conversion; they MUST NOT rely on
   ctypes truncation.
5. There is no defined ABI for strings, arrays, tensors, callbacks, threads,
   allocators, or Core Graph values in v0.1. Those remain unsupported.

The slice is validated on Linux only. Windows DLL exports, macOS dylib
packaging, symbol versioning, and cross-compilation are not established by the
current tests.

## 2. Core Graph wire format (`nova.graph/0.1`)

The portable executable interchange currently defined by NOVA is the JSON
graph module, not a native object format:

- `format` MUST be `nova.graph/0.1`;
- module metadata, declared capabilities, graph definitions, unique node IDs,
  explicit operation names and versioned inputs/outputs, literals/inputs, and
  named graph outputs follow `spec/NOVA-IR-v0.1.md`;
- JSON parsing rejects duplicate keys and non-finite numbers, and enforces
  bounded size/depth/node budgets where the loader/validator applies them;
- operations MUST be registered in the live operation catalog; unsupported
  types/operations/backends fail closed (`nova.unsupported.*`).

The Python reference interpreter, compiled Python backend, browser verifier,
and WASM subset each implement declared subsets of the graph contract. Support
per backend is published in `docs/support-matrix.md` and
`docs/operation-passports.json`; an unsupported backend MUST report
unsupported instead of changing semantics.

## 3. Portable JSON envelopes

The following versioned JSON envelopes are public interoperability points. Each
uses closed fields and rejects unknown fields unless its contract explicitly
allows extension:

| Envelope | Producer/validator | Purpose |
|---|---|---|
| `nova.receipt/0.1`, `/0.2`, `/0.3` | `src/nova/receipt.py` | Graph execution replay evidence; v0.3 records trusted base and effect assumptions. |
| `nova.signed-receipt/0.1` | `src/nova/receipt.py` | HMAC-SHA256 wrapper over a receipt; host-key authentication only. |
| `nova.proof-artifact/0.1`, `nova.proof-artifact-report/0.1` | `src/nova/proof_artifact.py` | Proof-artifact envelope integrity and report; not a proof checker. |
| `nova.agent-envelope/0.1`, `nova.agent-operation-discovery/0.1`, `nova.agent-capabilities/0.1` | `src/nova/agent_protocol.py`, `schemas/agent/` | Provider-neutral agent messages, catalog discovery, and capability manifest. |
| `nova.archive-execution/0.1`, `NOVA-OBS-ARCHIVE/0.1` | `src/nova/archive.py`, `docs/spec/executable-archive-contract.md` | Explicit archive-to-graph bindings and exported observation records. |
| `nova.tensor-descriptor/0.1` | `src/nova/tensor.py` | Typed finite `f64` tensor descriptor/extraction contract. |
| `nova.package-manifest/0.1`, `nova.package-lock/0.1` | Published in `docs/standards/specifications.md` section 5 | Reserved package contract; no validator/tooling implemented yet. |

All digests in these envelopes are SHA-256 over canonical UTF-8 JSON or
declared canonical payload bytes. Canonical JSON uses sorted object keys,
compact separators, and allows only finite JSON numbers. Base64 payloads use
canonical padded encoding. Digests and HMAC wrappers do not by themselves prove
authorship, truth, or formal correctness.

## 4. Version negotiation and unsupported behavior

- Agent protocol version negotiation selects the newest exact advertised
  `major.minor` string supported by both peers; the current local version is
  `0.1`.
- ABI version checks compare exact major/minor using the packed integer.
- Format identifiers are never silently upgraded. Unknown formats, unsupported
  versions, unknown fields, bad digests, and malformed encodings fail closed
  with an error from the stable taxonomy in `src/nova/errors.py` or an explicit
  validation error.
- Unsupported backends report `unsupported` for the operation/case; they MUST
  NOT emulate with different semantics.

## 5. Stability boundaries and gaps

- No stable native ABI exists for arrays, tensors, strings, records, regions,
  capabilities, or Core Graph execution. Those need versioned ABI design,
  cross-platform tests, and independent implementations.
- There is no C++ exception or Rust panic convention across the ABI; host
  bindings must not unwind across the boundary.
- No package registry/tooling, no agent transport/authentication, no formal
  proof checker guarantee, and no signed-release identity proof is implied by
  this document.
- The `nova.graph/0.1` core contract remains draft/not frozen; ABI changes
  require new versioned identifiers and tests before adoption.
