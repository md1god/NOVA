# Agent artifacts (U14-2)

`src/nova/agent_artifacts.py` defines a closed, versioned JSON artifact envelope
for agent workflows. Each artifact carries exactly:

`format`, `kind`, `artifactId`, `producer`, `payload`, `digest`.

- `format` is `nova.agent-artifact/0.1`.
- `kind` is one of `task`, `source`, `core`, `plan`, `patch`, `diagnostics`,
  `tests`, `receipt`, or `proof`.
- `artifactId` is a bounded identifier (`[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`).
- `producer` is a closed `{name, version}` object of bounded name/version
  tokens.
- `digest` is lowercase 64-hex SHA-256 over canonical JSON of the body (all
  fields except `digest`, sorted keys, compact separators, valid UTF-8, finite
  numbers). The digest binds bytes for integrity; it is not authentication or
  an authorship proof.

## Payload contract

| Kind | Required payload fields | Additional rules |
|---|---|---|
| `task` | `title`, `status`, `acceptanceCriteria` | status in `open`, `in_progress`, `complete`, `partial`, `blocked`; optional unique relative `owns` paths and unique `dependsOn` ids. |
| `source` | `path`, `language`, `contentDigest`, `byteLength` | relative POSIX-style path with no `.`/`..` segments; digest of content bytes; non-negative integer byte length. |
| `core` | `graphFormat`, `moduleDigest`, `graphs` | `graphFormat` is `nova.graph/0.1`; unique non-empty graph names; optional operation names. |
| `plan` | `steps` | non-empty list of closed `{id, action, target}` steps with unique ids. |
| `patch` | `baseDigest`, `entries` | entries have `path`, `change` (`added`/`modified`/`deleted`), optional digests/diff; added requires `afterDigest` only, modified requires differing before/after digests, deleted requires `beforeDigest` only; duplicate paths rejected. Does not apply the patch. |
| `diagnostics` | `diagnostics` | list of `{severity, code, message}` plus optional relative path and positive line/column; severity in `error`, `warning`, `info`. |
| `tests` | `command`, `status`, `counts` | command is a non-empty argument array; status in `passed`, `failed`, `error`, `skipped`, `unsupported`; counts are `{total, passed, failed, skipped, unsupported}` summing to total; `passed` requires zero failed and positive passed; `failed` requires positive failed. Optional `logDigest`. |
| `receipt` | `receiptFormat`, `receiptDigest` | receipt format in `nova.receipt/0.1`, `/0.2`, `/0.3`, `nova.signed-receipt/0.1`, `nova.provided-receipt/0.1`; digest of the receipt bytes/JSON; optional bounded summary. |
| `proof` | `proofFormat`, `proofDigest`, `formalStatus` | `proofFormat` is `nova.proof-artifact/0.1`; `formalStatus` is only `incomplete` or `candidate` (never `proved`/`verified`); optional `checkerId`. |

## JSON Schemas and encoding

- `tools/generate_agent_artifact_schemas.py` generates one closed JSON Schema
  per kind under `schemas/agent/agent-artifact-<kind>-0.1.schema.json`;
  `--check` fails if checked-in schemas drift from the validator schema.
- `make_artifact` validates the payload and computes the digest.
- `validate_artifact` rejects non-objects, missing/extra envelope or payload
  fields, wrong formats/kinds, malformed ids/paths/digests, invalid payload
  rules, and digest mismatch; returns a defensive deep copy.
- `encode_artifact` returns canonical UTF-8 JSON bytes.
- `decode_artifact` enforces the 1 MiB artifact byte budget, valid UTF-8,
  duplicate-key rejection, non-finite token rejection, JSON depth/node limits
  through the shared canonical encoder, and full validation.
- `artifact_report` returns `nova.agent-artifact-report/0.1` with
  `digestValid`/`payloadValid` true, and always `authenticated: false`,
  `formalProof: false`.

## Limits

- Schema validation and digest integrity only: no signature, identity check,
  timestamping, transport, storage, or remote execution.
- `source`, `core`, `receipt`, and `proof` payloads reference content by digest;
  the artifact does not embed or re-verify the referenced object.
- Proof artifacts are references/status markers, not proof checking.
- Patch artifacts describe changes; applying patches remains an explicit caller
  action outside this module.
