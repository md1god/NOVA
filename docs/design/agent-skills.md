# Agent skills that produce code, tests, and evidence (U14-6)

`src/nova/agents/skills.py` implements closed skill manifests, evidence
packets built from validated `nova.agent-artifact/0.1` artifacts, and a
fail-closed completion gate so an agent cannot close work with code alone.

## Skill manifest (`nova.agent-skill/0.1`)

A skill is a closed JSON object with exactly:

`format`, `name`, `version`, `description`, `requiredKinds`, `evidenceKinds`,
`minTestsPassed`, `instructions`.

- `name` matches `^[a-z][a-z0-9-]{0,63}$`; `version` is semantic
  `major.minor.patch`; `description` is 1..512 characters.
- `requiredKinds` is a sorted unique list of known artifact kinds; it must
  include `tests` and at least one code kind (`core`, `patch`, or `source`).
- `evidenceKinds` is a sorted unique non-empty subset of the evidence kinds
  `proof` and `receipt`.
- `minTestsPassed` is an integer in 1..1,000,000.
- `instructions` is 1..16 strings of 1..256 characters each.

`make_skill(...)` normalizes and sorts kind lists into a validated manifest;
`validate_skill(value)` checks the closed field set and all rules and returns
a defensive deep copy. `skill_digest(skill)` is SHA-256 over the validated
manifest's canonical JSON bytes.

Three built-in skills ship as valid manifests:

| Skill | Required kinds | Evidence kinds | Min tests passed |
|---|---|---|---|
| `close-task` | `patch`, `tests` | `proof`, `receipt` | 1 |
| `fix-bug` | `patch`, `tests` | `receipt` | 1 |
| `add-feature` | `core`, `source`, `tests` | `proof`, `receipt` | 1 |

`builtin_skill_names()` and `builtin_skill(name)` expose them by deep copy.

## Evidence packet (`nova.agent-evidence-packet/0.1`)

A packet is a closed JSON object with exactly:

`format`, `skill` (`{name, version}`), `skillDigest`, `taskId`, `artifacts`,
`summary`, `digest`.

- `taskId` matches `^[A-Z][A-Z0-9]*-[0-9]+$`.
- `artifacts` is 1..64 already-validated agent artifacts with unique
  `(kind, artifactId)` pairs, sorted by that key; each artifact is revalidated
  with `validate_artifact` and bounded by the artifact byte budget.
- `summary` is 1..2048 characters.
- `digest` is SHA-256 over the canonical JSON of the body (all fields except
  `digest`).

`make_evidence_packet(skill, task_id, artifacts, summary)` validates and sorts
artifacts and binds the packet to the exact skill name, version, and digest.
`validate_packet(value)` checks fields, artifact validity/sorting/uniqueness,
and the packet digest, returning a defensive deep copy.

## Completion gate

`check_evidence_packet(packet, skill)` validates both inputs and raises
`NovaError` with `code=nova.execution.precondition_failed`, category
`EXECUTION`, and `payload["violations"]` listing every unmet requirement:

1. Packet skill name/version must equal the supplied skill.
2. Packet `skillDigest` must equal `skill_digest(skill)` (any manifest change,
   including instructions, invalidates existing packets).
3. Every `requiredKinds` kind must be present at least once.
4. At least one `evidenceKinds` kind must be present.
5. Every `tests` artifact must have `status == "passed"` and zero failed
   tests; the maximum `counts.passed` across passing test artifacts must be at
   least `minTestsPassed`. At least one tests artifact is required.

When all checks pass the gate returns a `nova.agent-evidence-report/0.1`
object recording the skill reference/digest, task id, packet digest, artifact
kind counts, present evidence kinds, best passing test count, `status:
"passed"`, a canonical report digest, `authenticated: false`, and
`formalProof: false`.

## Limits and non-claims

- Packets embed already-validated artifact records and bind them by digest;
  externally referenced artifact content (receipts, proof digests, log
  digests) is not re-verified.
- Digests are integrity checks, not signatures, authentication, or authorship
  proof.
- The gate applies declared workflow requirements; it is not proof that the
  change is correct, the tests are sufficient, or the task is truly done.
- A `proof` artifact is a reference/status marker and does not mean a proof
  checker accepted the proof.
