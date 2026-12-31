# Agent governance: roles, scopes, branch isolation, and handoffs (U14-4)

`src/nova/agents/governance.py` provides the coordination layer for multi-agent
workflows: closed roles with maximum action sets, scoped grants bound to one
agent/task/branch, branch isolation checks, and auditable handoff records with
a hash-chained log.

## Roles

| Role | Actions | Allowed handoff targets |
|---|---|---|
| `observer` | `read` | none |
| `planner` | `read`, `propose`, `handoff` | `implementer` |
| `implementer` | `read`, `propose`, `write`, `test`, `handoff` | `reviewer`, `planner` |
| `reviewer` | `read`, `review`, `handoff` | `integrator`, `implementer` |
| `integrator` | `read`, `review`, `integrate`, `handoff` | `planner` |

`list_roles()`, `role_actions(role)`, and `handoff_transitions(role)` expose the
tables; unknown roles fail validation. Observers can read but cannot hand off.
Reviewers cannot write; integrators cannot write; only implementers can write.

## Scoped grants (`nova.agent-grant/0.1`)

A grant is a closed JSON object with exactly:

`format`, `agent`, `role`, `task_id`, `branch`, `actions`, `allowed_paths`.

- `agent` matches `^[a-z0-9][a-z0-9-]{0,31}$`; `task_id` matches
  `^[A-Z][A-Z0-9]*-[0-9]+$`.
- `branch` must equal `agent/<agent>/<task_id>` (the single isolated branch for
  that agent and task).
- `actions` is a sorted non-empty subset of the role's actions.
- `allowed_paths` is a non-empty list of relative POSIX path entries: a file
  entry matches exactly that file; an entry ending in `/` matches the directory
  prefix. Entries reject traversal (`..`, `.`, empty segments), absolute paths,
  and backslashes. Duplicate entries and duplicate actions are rejected.
- A grant with `write` must include at least one non-protected path entry.
- Grants are validated on every use; `validate_grant` returns a defensive deep
  copy. Grants do not expire and carry no signature.

`make_grant(agent, role, task_id, actions=None, allowed_paths=None)` defaults
`actions` to the full role action set and sorts/deduplicates input actions.

## Authorization (`authorize(grant, action, path=None, *, branch=None)`)

Returns `True` or raises `NovaError`; it never returns false. Checks are
fail-closed:

1. Validate the grant (closed fields, branch binding, role subset, paths).
2. Unknown actions raise `nova.capability.authority_mismatch`; actions not in
   the role or not in the grant raise `nova.capability.missing`.
3. If `branch` is supplied it must equal the grant branch and must not be a
   protected branch (`main`, `master`, `release/*`); otherwise
   `nova.capability.authority_mismatch`.
4. `read`, `write`, and `test` require a repository path. `propose`, `review`,
   `handoff`, and `integrate` accept an optional path.
5. Paths must be relative POSIX paths with no traversal;
   `write` on protected prefixes (`spec/`, `docs/spec/`, `.github/`) is denied
   with `nova.capability.authority_mismatch` even if the grant lists them.
6. The path must match an `allowed_paths` entry inside the grant scope.

Agent branches are generated only via `task_branch(agent, task_id)` and checked
with `validate_branch`; protected branches and other agents' or other tasks'
branches are rejected. This module does not run git; callers must still enforce
branch protection in the hosting platform.

## Auditable handoffs (`nova.agent-handoff/0.1`)

A handoff is a closed JSON object with exactly:

`format`, `handoff_id`, `sequence`, `task_id`, `from`, `to`, `from_branch`,
`to_branch`, `base_commit`, `head_commit`, `changed_paths`, `artifacts`,
`summary`, `previous_digest`, `digest`.

- `from`/`to` are closed `{agent, role}` objects with different agents and a
  transition allowed by the table above (`nova.capability.authority_mismatch`
  otherwise).
- `from_branch`/`to_branch` are the isolated branches of sender/receiver for the
  same task and must differ.
- `base_commit`/`head_commit` are lowercase 40-hex commit ids. A non-empty
  `changed_paths` list requires them to differ.
- `changed_paths` is a sorted unique list of relative paths. On construction,
  every changed path must be non-protected and readable by the receiver grant.
  An `implementer` sender must also have write scope on each path (authorship);
  a `reviewer` or `integrator` sender must have read scope (forwarding a
  reviewed/integrated change set); a `planner` sender cannot hand off changed
  paths (plans travel as artifact references).
- `artifacts` is a sorted unique list of closed `{kind, digest}` references with
  `kind` in `task`, `source`, `core`, `plan`, `patch`, `diagnostics`, `tests`,
  `receipt`, `proof` and `digest` a lowercase 64-hex SHA-256 digest.
  Referenced content is not embedded or verified.
- `summary` is 1..4096 characters.
- `previous_digest` is `null` for sequence 1 and a 64-hex digest for later
  sequences.
- `digest` is SHA-256 over canonical JSON of the body (all fields except
  `digest`), using the shared agent-protocol canonical encoder.

`make_handoff(sender_grant, receiver_grant, ...)` validates both grants, checks
the same task, authorizes `handoff` for both sides, enforces changed-path
rules, normalizes/sorts lists, and computes the digest.
`validate_handoff(value)` validates all fields and the digest and returns a
defensive deep copy.

## Chain of custody

`HandoffLog` is an append-only in-memory chain:

- appends validate each handoff, require `sequence` to start at 1 and increase
  by one, require `previous_digest` to equal the prior digest, require the same
  `task_id`, require `from.agent`/`from.role` to equal the prior
  `to.agent`/`to.role`, and require `from_branch` to equal the prior
  `to_branch`;
- duplicate `handoff_id` values are rejected; `handoffs` returns deep copies;
- `verify_handoff_chain(handoffs)` (and `HandoffLog.verify()`) returns
  `nova.agent-handoff-report/0.1` with `count`, `task_id`, `first_digest`,
  `root_digest`, sorted `agents`, `chain_valid: true`, `authenticated: false`,
  and `formal_proof: false`.

## Limits and non-claims

- Coordination metadata only. The module does not authenticate agents, sign
  records, inspect git diffs/commits, or configure repository permissions.
- The digest chain is tamper-evident only relative to an externally anchored
  `root_digest`. Anyone who can rewrite the entire log can compute a new valid
  chain; re-signing the tail of a log is accepted.
- A valid handoff records intended coordination and scope compliance; it is not
  proof that the described work occurred or was correct.
- Artifact references and commit ids are checked for shape and scope only.
