# PROGRESS (resumable)

Updated: 2027-01-01 (main after #694 merged)

## State
- main: 91bc15f (fix(wasm): reject negative/bool uleb128 input (#694))
- No PRs merged by this run except #694 (merged, CI green, suite Ran 2307 tests EXIT:0).
- Open PRs (do not merge until full suite + CI green on merged head):
  - #695 https://github.com/md1god/NOVA/pull/695 head 1d4a334ada15aba5e712f60731c77c9b0ffd29b5 (fix/deployment): zip limits in verify_package. CI GREEN. Full suite was RUNNING (see /tmp/suite695.log on Codespace). Merge when suite confirms EXIT:0 and CI still green.
  - #696 https://github.com/md1god/NOVA/pull/696 head 8b606449571b658168b7c35ac35e0670ed0cf38c (fix/packages): validate resolved payload name/version. CI: 3.10 was pending at last check (others green). Full suite RUNNING (/tmp/suite696.log). Merge when green.

## Step 1 hardening (remaining)
- supply_chain.py: provenance() trusts lock_sha256 unchecked. REPRODUCED (tampered lock_sha256 accepted). Worktree /workspaces/NOVA-fix-sc2 (origin/main) has partial fix started but test insertion was messy; redo cleanly: use artifact_digest(lock) in provenance() and validate deps is list; add failing test then fix; one PR.
- core.load_module: string arg silently read as file; size checked only after encoding. NEEDS CARE: string-path loading is used by CLI. Safe fix: early reject if len(raw) > MAX_MODULE_BYTES before encode; consider only treating as file when Path-like AND not parseable JSON? avoid breaking CLI. Reproduce first.
- text.py: handle/fails body reading caller nodes (scope leak); id collisions (__ret, name__local); a match arm graph that bypasses pending helper graphs; Enum.Variant accepted with a non-i32 type. NOT DONE. Needs failing tests per case. One PR per file (text.py is one file).

## Step 2
- docs/AUDIT-BACKLOG.md: record medium/low audit items without fixing. NOT DONE.

## Step 3 roadmap partials
- 53 partial tasks (tools/roadmap_progress.py). Classification: most blocked/large; only small software slices feasible (U6-5 generator slice etc) but do not mark complete unless every acceptance item has evidence.
- No roadmap task completed this run.

## Next actions (resume)
1. Check #695/#696 suite logs (`grep "^Ran " /tmp/suite695.log /tmp/suite696.log`) and CI; merge when green.
2. Finish supply_chain PR (clean).
3. Fix core.load_module with non-breaking repro.
4. Fix text.py issues with failing tests.
5. Write docs/AUDIT-BACKLOG.md.
6. Continue software-closeable roadmap slices (U6-5 binding generator real+used+tested) as small PRs; keep partial unless fully evidenced.
