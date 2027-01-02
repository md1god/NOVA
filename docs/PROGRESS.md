# PROGRESS (resumable)

Updated: 2026-04 (autonomous run)

## Main
- main includes merged hardening PRs: #694 #695 #696 #697 #698 #699 #700 #701 #702.

## Merged (this run)
- #694 fix(wasm): reject negative/bool uleb128 input — repro: _uleb(-1) hung (exit 124). Suite Ran 2307 EXIT:0. CI green.
- #695 fix(deployment): enforce zip limits in verify_package — repro: no entry/count/size bounds. Suite Ran 2308 EXIT:0. CI green.
- #696 fix(packages): validate resolved payload name/version — repro: tampered payload returned wrong name/version. Suite rerun Ran 2307 EXIT:0. CI green.
- #697 docs: PROGRESS/AUDIT-BACKLOG.
- #698 fix(supply-chain): verify lock digest before provenance — repro: tampered lock_sha256 accepted. Suite Ran 2308 EXIT:0. CI green.
- #699 fix(core): reject oversized inline module before UTF-8 encode — repro: size checked only after encode. Suite Ran 2310 EXIT:0. CI green.
- #700 fix(text): route ref-arm match helper through pending_helper_graphs. Suite Ran 2310 EXIT:0. CI green.
- #701 docs: progress/backlog update.
- #702 fix(text): avoid __ret node-id collision in match/handle helpers — repro: graph input named __ret collided with helper internal __ret. Suite Ran 2314 EXIT:0. CI green.

## Hardening status
- Reproduced/fixed/merged: wasm uleb negative, deployment zip limits, packages resolve name/version, supply_chain lock_sha256 trust, core early size guard, text ref-arm pending helpers, text __ret collision.
- Not reproduced/safely fixable (recorded): core.load_module string-path reads file (CLI depends), text.py handle/fails scope leak, text.py name__local collision, text.py Enum.Variant non-i32 type. See docs/AUDIT-BACKLOG.md.

## Roadmap
- 53 partial tasks remain (tools/roadmap_progress.py at last check). No task marked complete without full evidence.
- External/hardware/independent-party items listed in docs/BLOCKED.md.
- GPU evidence notebook added: docs/colab/gpu_benchmarks.ipynb (needs human-run output; does not close GPU tasks).

## Resume
1. Pick a small software-closeable partial roadmap slice with a concrete failing/negative test or verifiable artifact.
2. One PR per task/file; full suite + CI green before merge.
3. Keep tasks PARTIAL unless every acceptance item has evidence.
4. Do not weaken tests; no spec edits; no secrets/payments/cloud resources.
