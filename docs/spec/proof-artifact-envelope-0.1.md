# U12-1 — Separate execution receipts from proof artifacts

**Status: partial implementation.** Execution receipts remain in `nova.receipt`; proof artifacts have a distinct `nova.proof-artifact/0.1` envelope and validator. The validator checks envelope structure and payload digests only. No NOVA proof checker exists.

## 1. Evidence types remain distinct

| Evidence | Format / API | Meaning |
|---|---|---|
| Execution receipt | `nova.receipt/0.1`, `/0.2`, `/0.3`; `make_receipt` / `verify_receipt` | Replays a selected graph with recorded inputs and compares results on the named interpreter/Python backends, plus runtime contract verdicts and host assumptions where applicable. |
| Proof artifact | `nova.proof-artifact/0.1`; `validate_proof_artifact` | Validates a proposed proof envelope, typed claim category, proposition payload encoding, assumptions, proof payload encoding and SHA-256 payload digests. |
| Proof artifact report | `nova.proof-artifact-report/0.1`; `proof_artifact_report` | Reports envelope and payload-digest integrity while setting formal status to `incomplete`. |

These formats are not interchangeable. A receipt never gains proof fields. A proof artifact does not re-execute a receipt. Neither a receipt digest nor a proof-payload digest authenticates the publisher.

## 2. Proof artifact envelope

The v0.1 envelope binds:

- claim kind (`functional-correctness`, `memory-resource-safety`, `termination`, `effect-authority-safety`, `compiler-refinement`, or `target-correspondence`);
- subject module format/digest, Core semantic version, graph, operation identifiers and semantic versions, and optional target-model identity;
- a machine-readable proposition payload;
- explicit assumptions with a closed set of kinds and source labels;
- an opaque proof payload with a declared format/version;
- producer tool/version and optional agent-assisted marker.

Proposition, assumption-statement and proof payloads use canonical padded base64 with a SHA-256 digest over the decoded bytes. The validator checks the bytes and their digests, but it does not parse a theorem language, type-check the proposition, or verify the proof object.

## 3. Resource and validation boundaries

- Artifact JSON: at most 16 MiB, depth 32, and 100,000 JSON nodes.
- Each proposition/assumption/proof payload: at most 8 MiB decoded.
- Assumptions: at most 1,024 entries; operation references: at most 100,000.
- Unknown fields, unknown claim/assumption kinds, malformed base64, non-canonical base64, digest mismatch, duplicate assumption IDs, and duplicate operation/version pairs fail closed.
- Artifact size is preflighted before JSON serialization; decoded payload sizes are checked before further processing.

## 4. Formal status and trusted boundary

`proof_artifact_report` always emits `formal_status: incomplete` and `checker: null`. The report says only that the envelope and declared payload digests are structurally consistent. It must never report `accepted`, `formally_proved`, or `verified`.

To move beyond this partial envelope, NOVA still needs a versioned proposition language, type/semantic binding rules, canonical proof terms, a small independent proof checker, a checker identity/digest, assumption and invalidation rules, and conformance vectors. Solver or AI output remains an untrusted candidate until the independent checker accepts the exact proposition.

## 5. Compatibility

Existing receipt formats 0.1/0.2/0.3 and their digests are unchanged. A proof artifact may later reference a receipt digest through a separately versioned subject extension, but receipt replay is not a proof check. Runtime `ensure` results remain facts about one execution only.

## 6. Acceptance evidence

Regression coverage is in `tests/test_proof_artifact.py`. It checks valid envelope handling, malformed/extra fields, claim/assumption enums, base64/digest integrity, duplicate identifiers, target-model/producer schema, size preflight, and that execution receipts still verify without proof fields.

U12-1 remains partial until a formal checker and typed proposition/proof semantics are independently specified and implemented.
