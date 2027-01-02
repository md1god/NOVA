# PROGRESS (resumable)

Updated: 2026-04 (autonomous run)

## Main
- main includes merged hardening PRs: #694 #695 #696 #697 #698.

## Merged (this run)
- #694 fix(wasm): reject negative/bool uleb128 input (prevents infinite loop) — repro: _uleb(-1) hung (exit 124). Suite Ran 2307 EXIT:0. CI green. Merged.
- #695 fix(deployment): enforce zip limits in verify_package — repro: no entry/count/size bounds. Suite Ran 2308 EXIT:0. CI green. Merged.
- #696 fix(packages): validate resolved payload name/version — repro: tampered payload returned wrong name/version. Suite rerun Ran 2307 EXIT:0 (first run had unrelated autopilot worktree-lock flake, passed alone). CI green. Merged.
- #697 docs: add PROGRESS and AUDIT-BACKLOG (resumable). Merged.
- #698 fix(supply-chain): verify lock digest before provenance — repro: tampered lock_sha256 accepted. Suite Ran 2308 EXIT:0. CI green. Merged.

## Open (merge when suite+CI green)
- #699 fix(core): reject oversized inline module before UTF-8 encode — repro: size checked only after encode; early char-count guard added. Targeted test OK. CI green. Full suite running at last check.
- #700 fix(text): route ref-arm match helper through pending_helper_graphs — ref-arm appended directly to module.graphs bypassed pending helpers. Enum-match tests OK. CI green. Full suite pending.

## Step 1 hardening remaining (needs repro + failing test + fix + PR)
- core.load_module: string arg silently read as file (CLI depends on string-path behavior) — risky to change; record/handle carefully.
- text.py: handle/fails body reading caller nodes (scope leak) — needs precise repro.
- text.py: id collisions `__ret`, `name__local` — repro: graph input named `__ret` collides with match helper internal node `__ret` (NovaError duplicate node id). Needs fix.
- text.py: Enum.Variant accepted with non-i32 type — needs precise repro (scrutinee type already checked).

## Step 2
- docs/AUDIT-BACKLOG.md updated (record only).

## Step 3 roadmap partials
- 53 partial tasks remain (tools/roadmap_progress.py). No task marked complete without full evidence. Focus next on software-closeable slices; hardware/external-party items go to docs/BLOCKED.md when reached.

## Resume
1. Merge #699/#700 when their full suites EXIT:0 and CI green.
2. Fix remaining text.py hardening items with repro tests (one PR per file). Be careful not to break semantics.
3. Update PROGRESS/AUDIT-BACKLOG after merges.
4. Continue small software-closeable roadmap slices; keep partial unless every acceptance item has evidence.
