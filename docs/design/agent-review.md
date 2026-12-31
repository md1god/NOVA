# Independent adversarial review and multi-model disagreement (U14-5)

`src/nova/agent_review.py` implements deterministic review records and
multi-model panel aggregation for adversarial review workflows.

## Review record (`nova.agent-review/0.1`)

A review is a closed JSON object with exactly:

`format`, `review_id`, `target_digest`, `author`, `reviewer`, `verdict`,
`findings`, `rationale`, `digest`.

- `review_id` is a bounded identifier; `target_digest` is a lowercase 64-hex
  SHA-256 digest of the change/artifact under review.
- `author` and `reviewer` are closed `{agent, model}` identities with bounded
  identifiers. Independence is enforced on creation and validation: the
  reviewer agent must differ from the author agent and the reviewer model must
  differ from the author model (`nova.capability.authority_mismatch`).
- `verdict` is `approve`, `reject`, or `abstain`. Findings are closed
  `{id, severity, category, message}` objects with unique bounded ids, severity
  in `blocker`/`major`/`minor`/`info`, lowercase category token, and 1..2048
  character message; the list is sorted by `id` in canonical records.
- Verdict consistency rules: `approve` cannot carry `blocker`/`major`
  findings; `reject` requires at least one `blocker`/`major` finding;
  `abstain` cannot carry blocking findings.
- `rationale` is 1..4096 characters.
- `digest` is SHA-256 over canonical JSON of the body (all fields except
  `digest`). Digests bind bytes only; they are not signatures.

`make_review(...)` normalizes/sorts findings, enforces independence and
verdict rules, and returns a validated record. `validate_review(value)` checks
the closed field set, every rule, and the digest, returning a defensive copy.

## Panel report (`nova.agent-review-report/0.1`)

`build_review_report(reviews, *, target_digest, min_reviewers=2)` validates
every review and enforces panel rules:

- every review targets `target_digest`, has a unique `review_id`, a unique
  reviewer agent, and a unique reviewer model (multi-model panel);
- at most 32 reviews; `min_reviewers` is an integer 1..32.

The report sorts reviews by `(reviewer.agent, reviewer.model)` so output is
deterministic regardless of input order. It records:

- `review_count`, `min_reviewers`, `quorum_met`;
- `verdict_counts` (`approve`/`reject`/`abstain`) and `severity_counts`
  (`blocker`/`major`/`minor`/`info`);
- `unanimous` (all verdicts equal, non-empty) and `disagreement` (more than
  one verdict value);
- `models`, `model_count`, `cross_model` (at least two distinct reviewer
  models);
- pairwise `pairs` `{left, right, agree}` with `agreeing_pairs` /
  `disagreeing_pairs`;
- per-review summary rows (`review_id`, `reviewer`, `verdict`,
  `finding_count`, `digest`) in sorted reviewer order;
- `authenticated: false`, `formal_proof: false`, and a `digest` over the
  canonical report body.

Fail-closed `decision`:

| Condition | Decision |
|---|---|
| fewer reviews than `min_reviewers` | `insufficient_reviews` |
| quorum met and any `reject` | `rejected` |
| quorum met and every verdict is `approve` | `approved` |
| quorum met with any abstention and no reject | `needs_resolution` |

A single blocking reject therefore prevents approval, approvals mixed with
abstentions need explicit resolution, and approval requires unanimous
independent cross-model approval at quorum.

## Limits and non-claims

- Pure record validation and aggregation over supplied data: no model calls,
  agent authentication, signatures, or verification of reviewer reasoning.
- Identities are identifiers only; independence checks compare identifier
  strings, not real-world model or agent separation.
- A decision applies the workflow rules above; it does not prove the change is
  correct or the review is well-founded.
