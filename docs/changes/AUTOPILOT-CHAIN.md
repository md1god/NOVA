# AUTOPILOT-CHAIN

## Acceptance criteria
- [x] `.github/workflows/autopilot.yml` records the main SHA before the autopilot run.
- [x] A final workflow step runs only on `success()` and dispatches `autopilot.yml` only when `origin/main` moved to a commit whose subject starts with `auto(`.
- [x] Existing autopilot schedule/trigger/concurrency/job-if constraints remain unchanged.
- [x] `tests/test_autopilot_workflow_gate.py` covers the chain guard and passes.

## Evidence
- `python3 -m unittest tests.test_autopilot_workflow_gate` => 5 OK.
- Workflow keeps `cron: '0 * * * *'`, `workflow_dispatch`, `cancel-in-progress: false`, and `if: ${{ github.ref == 'refs/heads/main' }}`.

STATUS: complete
