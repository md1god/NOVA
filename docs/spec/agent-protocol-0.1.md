# U14-1 — Provider-neutral agent protocol foundation

**Status:** Partial implementation. Versioned JSON schemas, protocol-version negotiation, operation discovery, capability-manifest validation, and a bounded message envelope exist in src/nova/agent_protocol.py. No network transport or remote execution is provided.

## 1. Formats

| Format | Purpose |
|---|---|
| nova.agent-envelope/0.1 | A single provider-neutral proposal, patch, test-report, review, or status message. |
| nova.agent-operation-discovery/0.1 | A deterministic snapshot of the registered Core operation catalog plus SHA-256 digests. |
| nova.agent-capabilities/0.1 | Protocol versions, operation discovery, host-authority names and declared resource limits. |

JSON Schemas are published under schemas/agent/. The Python implementation validates the same closed top-level field sets before accepting a message.

## 2. Version negotiation

Peers advertise a non-empty list of canonical major.minor strings, newest first, with no duplicates and at most 16 entries. Negotiation selects the newest exact string supported by both peers. It does not assume compatibility between different major versions or between an unadvertised minor version. If no exact common version exists, validation reports an unsupported-protocol error.

The initial local implementation advertises only 0.1; later protocol versions require a new schema and explicit compatibility tests.

## 3. Envelope

The v0.1 envelope has exactly these fields: format, protocol_version, message_id, sender, recipient, kind, payload, capability_requirements.

- kind is one of proposal, patch, test-report, review, or status.
- payload is a JSON object.
- capability_requirements is a sorted, unique list of authority identifiers.

Unknown top-level fields are rejected. Duplicate JSON object keys are rejected during byte decoding. JSON numbers must be finite; values must be representable as JSON. IDs are bounded opaque identifiers, not identity proofs.

## 4. Operation discovery and capability manifest

Operation discovery is generated from nova.catalog.build_catalog(), not from a second manually maintained list. It records operation names, domains, signatures and determinism flags; a digest binds the catalog snapshot, and another digest binds the discovery document.

The capability manifest carries supported protocol versions, the operation-discovery snapshot, authority kinds used by the local Core effect registry, and receiver message-size, nesting-depth, and JSON-node limits.

An advertised authority is not a grant. A manifest does not authorize Trace.Write, File.Read, process access, file access, network access, or any other effect. A host must separately issue and validate its own capability tokens.

## 5. Resource and parsing rules

| Limit | v0.1 local implementation |
|---|---:|
| Envelope/encoded JSON | 1 MiB |
| JSON nesting depth | 32 |
| JSON value/object-key nodes | 100,000 |
| Protocol-version alternatives | 16 |
| Discovered operations | 100,000 |

The decoder first checks UTF-8 and byte length, then runs token preflight, then parses with duplicate-key rejection, then validates the closed envelope. Canonical output uses UTF-8, sorted object keys, compact separators and no NaN/Infinity. String and structure size is bounded before JSON serialization allocates the encoded output.

## 6. Trust and security boundaries

This is a schema and validation foundation only.

Not implemented: peer authentication, authorization, key distribution, or signatures; transport, retries, ordering, replay protection, or idempotency storage; remote patch application or remote code execution; host capability grants or delegation; sandboxing or proof that a remote agent's tests/reviews are truthful.

Digests detect content changes relative to a known digest; they do not authenticate the publisher. A remote peer's manifest is untrusted input and never overrides local policy. The local validator rejects malformed and oversized inputs; the caller remains responsible for authenticated transport and policy checks.

## 7. Acceptance evidence

Regression tests in tests/test_agent_protocol.py cover version negotiation, canonical envelopes, duplicate keys, invalid UTF-8/JSON, unknown fields, unsupported versions, payload bounds, discovery digests, manifest tampering, and the absence of implicit capability grants.

U14-1 remains partial until an independently reviewed schema/compatibility suite, authenticated peer identity, and a transport trust model are specified. Do not report universal agent interoperability or production security from this slice.
