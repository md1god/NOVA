# AUDIT-SRC-1

## Acceptance criteria
- [x] `tools/autopilot_tasks.json` audited with structural validation (not line-read due size).
- [x] JSON parses; task count/ID uniqueness/basic required fields checked.
- [x] `docs/audit/LEDGER.tsv` updated with evidence.
- [x] Batch size >=1500 lines (3861).

## Evidence
- `tools/autopilot_tasks.json` (3861 lines): JSON parsed (dict key `tasks`), 125 tasks, unique IDs 125, no missing id/title.

STATUS: complete
