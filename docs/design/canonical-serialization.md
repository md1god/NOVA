# Canonical Serialization, IDs, Source Maps, Graph Validation, and Version Compatibility

**Status:** U1-1 design/specification record (Stage 1). Normative for current `nova.graph/0.1` / reference implementation behavior described here; not a frozen Core v1 contract.
**Scope:** This document specifies the current verifiable contracts for canonical serialization, identifiers, source-map handling, graph validation, and version compatibility. It is intentionally tied to the reference implementation (`src/nova/core.py`, `src/nova/receipt.py`, `src/nova/bytes.py`) and existing specs.

## 1. Canonical serialization

### 1.1 Canonical JSON value

`nova.receipt.canonical(value)` is the canonical serialization used for digests:

- Encoding: JSON via `json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)`.
- Object member order: lexicographic by member name (`sort_keys=True`).
- Whitespace: none (`(",", ":")`).
- Numbers: JSON numbers as emitted by Python's JSON encoder; `NaN`, `Infinity`, and `-Infinity` are rejected (`allow_nan=False`). Non-serializable values are rejected.
- Text: ASCII-escaped JSON (`ensure_ascii=True`).
- Failure mode: values that cannot be canonically serialized raise `NovaError("Value is not canonically serialisable: ...")`.

This function defines digest identity, not a general-purpose pretty printer.

### 1.2 Digest

`nova.receipt.digest(value) = sha256(canonical(value).encode("ascii")).hexdigest()` (lowercase hex SHA-256).

### 1.3 Module / receipt JSON parsing boundaries

Module loading (`core.load_module`) and receipt verification parsing enforce:

- UTF-8 only. Byte inputs are decoded as UTF-8; invalid UTF-8 is rejected.
- Size bounds: module file/inline module <= 64 MiB (`MAX_MODULE_BYTES`); receipt file <= 64 MiB (`MAX_RECEIPT_BYTES`).
- JSON token preflight (`json_limits.preflight_json_tokens`) before parsing.
- Duplicate JSON object member names are rejected at any depth (`object_pairs_hook=_unique_json_object`).
- JSON constants `NaN`/`Infinity`/`-Infinity` are rejected.
- Non-finite float tokens are rejected (`parse_float` guard).
- The top-level module must be a JSON object.

`bytes` constants/inputs are JSON arrays of integers in `[0, 255]` (`bytes_mod.to_bytes`); normalized internal form may be a tuple, but exported/receipt-visible form is a JSON list.

### 1.4 Canonicalization scope

Canonicalization applies to semantic receipt/module/input/result/contract/trusted-base/assumption structures passed through `canonical()`. No canonical binary format is defined for `nova.graph/0.1` (see `spec/NOVA-IR-v0.1.md` section 11). A future binary format must define versioning, canonical ordering, integer/length encodings, bounds, malformed/oversized rejection, and hash/signature scope before being treated as canonical.

## 2. IDs and references

All identifiers are semantic data; display labels/comments do not define meaning.

### 2.1 Graph name

- Type: string.
- Must be non-empty after JSON parsing (`strip()` non-empty check).
- Max length: `limits.max_identifier_length` (default 256 Unicode code points as Python string length).
- Unique within a module (`Duplicate graph name`).

### 2.2 Node ID

- Type: string.
- Must be non-empty (`strip()` non-empty check).
- Max length: `limits.max_identifier_length` (default 256).
- Unique within a graph (`duplicate node id`).
- Node IDs are the stable references used by value refs, `requires`, `ensures`, and receipt/effect assumption records.

### 2.3 Value references

- Shape: `"<producer>.<output_name>"` (string containing `.`).
- Producer and output name must both be non-empty; output name must not contain `.`.
- Producer must exist in the same graph; referenced output must exist and have a known type.
- Graph outputs use the same reference shape.

### 2.4 Capability IDs and authorities

- Capability name (declaration key / node reference): `^[A-Za-z_][A-Za-z0-9_]*$`.
- Authority: `^[A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]*$` (for example `Trace.Write`, `File.Read`).
- A graph declares capabilities as `{name: authority}` with max count `limits.max_capabilities_per_graph` (default 64).
- A node may carry a `capability` field only when its operation's effect contract requires one; the referenced name must be declared and the authority must match exactly.

### 2.5 Graph input names

- A graph input is declared by a `core.input` node whose node ID is the input name.
- Execution input binding requires an object mapping names to values.
- Unknown supplied inputs are rejected. Missing declared inputs are rejected. No coercion is performed.

### 2.6 Receipt/signature IDs

- Receipt graph field: non-empty string and must name a graph present in the embedded module.
- Receipt assumptions `node` field: non-empty string <= 256 characters.
- Signed receipt `key_id`: non-empty string.

## 3. Source maps

### 3.1 Current status (v0.1)

No source-map field is part of the `nova.graph/0.1` semantic schema or receipt schemas.

- Module schema is closed: allowed module keys are exactly `{format, module, graphs}`.
- Graph schema is closed: `{name, nodes, outputs, capabilities, requires, ensures, adjusted_only}`.
- Node schema is closed: `{id, op, version, inputs, outputs, attributes, capability}`.
- Receipt schemas are closed per format (`nova.receipt/0.1`, `0.2`, `0.3` accept only their defined fields; unknown fields are rejected).

Therefore any `sourceMap`/`source_map` field is currently rejected as an unknown field. This is intentional: unknown fields might carry semantics and must not be silently ignored.

### 3.2 Decision

Source maps are non-semantic provenance metadata. They MUST NOT affect validation outcomes, execution results, effect ordering, capability checks, or receipt digests for an otherwise identical semantic module.

A future source-map design may be accepted only by an explicit versioned contract that specifies:

- where it lives (sidecar artifact or a new format/versioned field set);
- canonical encoding and ordering;
- ID references (graph/node IDs) and failure behavior for dangling references;
- whether it is included in any digest (default: excluded from semantic module/receipt digests unless a new receipt format states otherwise);
- privacy/safety constraints (source paths/content may be sensitive; omission must be allowed).

Until such a contract exists, producers should keep source mapping outside `nova.graph/0.1` semantic objects.

## 4. Graph validation

`core.validate_module(module, limits)` validates structure and returns a deterministic graph-name -> topological node-order mapping. Validation is fail-closed.

### 4.1 Structural/schema checks

- Module is an object with exact supported format `nova.graph/0.1` and no unknown module fields.
- `graphs` is a non-empty array; graph/node counts obey limits (`max_graphs`, `max_nodes_per_graph`, `max_total_nodes`).
- Each graph is an object with no unknown graph fields, valid unique name, valid `capabilities` declarations, and a `nodes` array.
- Each node is an object with no unknown node fields, valid unique ID, known operation, and integer `version == 1`.

### 4.2 Operation/type checks

- `inputs`/`outputs`/`attributes` must be objects.
- `core.input`: no inputs/attrs, output `value` only, type in supported input types.
- `core.const`: no inputs, output `value` only, exactly one `value` attribute, constant type/range/finite/bytes-shape checks.
- `core.region.if`: declared branch graph names/args/result shape checked by region rules; input refs must exist.
- `core.loop.fold`: attributes/inputs/state graph checked by loop rules.
- Registry ops: exact input names, no attrs, one output named `value`, supported output type, input/output type compatibility, and `bool.select` value-type consistency.
- Effectful ops require the declared capability name/authority; pure ops reject a `capability` field.

### 4.3 Graph/dataflow checks

- Every value reference resolves to an existing producer output in the same graph.
- Dependencies are induced by value references. Cycles are rejected (Kahn topological order).
- Ordering is deterministic: Kahn order with priority `(is_urgent_precondition ? 0 : 1, node_id)` where urgent nodes are `requires` entries and their transitive dependencies.
- Conflicting effects (same effect kind) must have an explicit dependency ordering; validation rejects conflicting unordered effectful nodes.
- Graph outputs must reference existing producer outputs.

### 4.4 Contract checks

- `requires`/`ensures` (when present) are arrays of node IDs, no duplicates, max size bounded by node limit.
- Every referenced node must exist and produce `bool`.
- `adjusted_only`, when present, must be `true`.
- Adjusted-only taint: raw-p operations taint; adjusting operations clear taint for their result; taint propagates through data dependencies and through conditional-region selected result when a branch result is tainted. Any tainted graph output is rejected for `adjusted_only: true` graphs. Region graph nesting is validated as a DAG before taint propagation.

### 4.5 Limits

Default limits (`core.Limits`): 64 graphs, 100,000 nodes/graph, 250,000 total nodes, 256-char identifiers, 64 capabilities/graph, 1,000,000 max array/bytes length, 100,000 max permutations, 20,000,000 max permutation work, 20,000,000 max matrix work, 5,000,000 max selected conditional-region work. Callers may pass stricter/looser limits where API allows.

Validation success means the module passed implemented checks. It does not prove high-level intent, safety outside the model, or fitness for purpose.

## 5. Version compatibility

### 5.1 Module format

- Supported module format: exact string `nova.graph/0.1`.
- Missing or unknown format is rejected.
- Unknown module/graph/node fields are rejected (closed schema). There is no silent forward-compatible field passthrough in v0.1.

### 5.2 Operation versions

- Every node carries integer `version`.
- Supported operation version in v0.1 implementation: `1` only.
- Unknown operation IDs or unsupported versions are rejected.

### 5.3 Receipt versions

- `nova.receipt/0.1`: fields `{format, graph, module, inputs, result, digests, backends}`; digests over `module,input,result`; no contracts; graph with ensures is invalid for v0.1 receipt.
- `nova.receipt/0.2`: adds `contracts`; requires graph with ensures; digests over `module,input,result,contracts`.
- `nova.receipt/0.3`: effectful receipt; adds `trustedBase` and `assumptions`; may include `contracts` only when ensures exist; digests cover `module,inputs,result,(contracts),trustedBase,assumptions` as present.
- All receipt formats require `backends == ["interpreter", "python"]` for this reference receipt verifier.
- Unknown receipt fields and unknown digest fields are rejected.

### 5.4 Signed receipt wrapper

- `nova.signed-receipt/0.1` wraps a receipt with `scheme=hmac-sha256`, `key_id`, `receipt_digest`, `signature`, `receipt`.
- Signature is over canonical receipt bytes; verification is fail-closed. It proves key possession for that digest, not public identity or truth.

### 5.5 Compatibility policy

- New semantics require a new explicit version (module format, operation version, receipt format, or new operation ID/version).
- Validators/executors/verifiers fail closed on unknown versions, unknown fields, unknown ops, and malformed canonical data.
- Existing valid `v0.1` module/receipt artifacts remain valid only under the rules of their declared versions.
- Source maps and other metadata must not be smuggled into closed v0.1 schemas without a versioned spec and conformance tests.

## 6. Evidence / tests

The U1-1 test slice pins this contract with `tests/test_canonical_serialization.py`:

- canonical JSON ordering/ASCII/no-whitespace behavior and digest stability;
- duplicate-key rejection and non-finite JSON rejection at load boundary;
- ID/reference validation (graph/node uniqueness, bad refs, capability name/authority rules);
- closed-schema rejection (unknown module/graph/node fields, including source-map-like fields);
- version rejection (`format` mismatch, unsupported op version, unknown receipt format/fields);
- graph validation determinism (same module -> same order) and cycle/contract/effect-ordering checks.

This is evidence for the documented contracts, not a proof of all possible implementations.
