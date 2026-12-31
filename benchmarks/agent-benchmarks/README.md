# Agent benchmark harness (U14-7)

`agent_benchmarks.py` and `run_benchmark.py` measure token cost, output
validity, correctness, task completion, and repair rate for NOVA agent
workflows (`nova`) against source-code baselines (`source`).

This is a deterministic reducer over **recorded** trial data. It does not call
models, run tests, or authenticate results. The repository contains only a
clearly labelled synthetic fixture under `fixtures/` for tests; no empirical
model benchmark numbers are claimed here.

## Protocol for a real benchmark

1. **Preregister** a manifest (`nova.agent-benchmark/0.1`) before running
   trials: fixed `benchmarkId`, description, task list (`taskId` +
   description), model list, and `replicates`. Store it in the change note or
   results PR before collecting outcomes.
2. **Prepare paired tasks.** Every `(taskId, model, replicate)` cell runs both
   arms on the same base commit, prompt/task description, available tools, and
   budget policy. Only the workflow differs:
   - `source`: direct source-code editing baseline (no NOVA agent protocol
     artifacts required; the same tests decide correctness);
   - `nova`: NOVA agent workflow (typed artifacts, skills, governance, and
     review rules as applicable).
3. **Record one trial per cell and arm** (`nova.agent-benchmark-trial/0.1`):
   - `tokens.input` and `tokens.output`: non-negative integers from the
     provider usage report for the whole attempt, including repairs;
   - `valid`: whether the produced output passed the declared schema/format
     validation (for both arms, use the same validity definition);
   - `correct`: whether the held-out/preexisting task tests passed; must be
     `false` when `valid` is `false`;
   - `completed`: whether the task reached the completion bar (`valid` and
     `correct`, plus the task's declared completion checks); must be `false`
     unless both `valid` and `correct` are `true`;
   - `repairAttempts`: number of repair rounds after the first failed
     artifact/test result (`0..1000`);
   - `outputDigest`: lowercase SHA-256 of the canonical final patch/output;
   - `model`, `replicate`, `taskId`, `arm` matching the manifest.
4. **Do not cherry-pick or drop trials.** Delete no failed cells, do not rerun
   a model selectively, and record every attempted cell. The evaluator fails
   closed unless the complete `tasks × models × replicates × {nova, source}`
   matrix is present exactly once with unique ids.
5. **Evaluate deterministically**:

   ```sh
   python3 benchmarks/agent-benchmarks/run_benchmark.py \
     --manifest manifest.json --trials trials.json --out report.json
   ```

   Exit code 0 means the report was produced; exit code 2 means invalid input,
   duplicate JSON keys, non-finite numbers, or an incomplete/duplicate matrix
   (violations are printed to stderr).
6. **Publish raw trials + manifest + report.** Reviewers can recompute the
   report digest. Digests bind canonical bytes only; they are not signatures
   or proof that trials were executed honestly.

## Metrics

For each arm the report includes:

- `tokenCost`: input, output, total tokens, and mean total tokens per trial;
- `validity`: count, total, rate;
- `correctness`: count, total, rate;
- `completion`: count, total, rate;
- `repair`: trials with repair attempts, rate, total attempts, mean attempts,
  and `successRate` (completed repaired trials / repaired trials; `0.0` when no
  trial needed repair).

`baselineComparison` reports paired `nova` vs `source` differences over the
same `(taskId, model, replicate)` cells: deltas for token total/mean, validity
rate, correctness rate, completion rate, repair rate, mean repair attempts,
`tokenSavingsFraction = (source - nova) / source`, and paired outcome counts
(`tokensLower`/`Higher`/`Equal`, `validityBetter`/`Worse`/`Equal`,
`correctnessBetter`/`Worse`/`Equal`, `completionBetter`/`Worse`/`Equal`,
`repairFewer`/`More`/`Equal`). `perTask` rows show per-task token totals,
completions, and repaired trials for both arms so aggregate gains are not
hidden by task mix.

All metrics are descriptive counts/rates over the recorded matrix. No
significance test is implied, and small or single-model samples are not
evidence of general superiority.

## Limits

- Recorded outcomes are self-reported; independent replication requires raw
  outputs, test logs, and provider usage logs.
- Token counts are provider-reported usage, not billing statements.
- Correctness depends on the task tests chosen during preregistration; weak or
  missing tests inflate both arms.
- `nova` and `source` workflows must be given comparable time, tool, and token
  budgets for a fair comparison; the harness checks schema and completeness,
  not fairness of execution.
- Fixture `sample_manifest.json` / `sample_trials.json` are synthetic and exist
  only to exercise the tests and CLI.

See `docs/changes/U14-7.md` for the change evidence.
