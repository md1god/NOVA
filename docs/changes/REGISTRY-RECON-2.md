# REGISTRY-RECON-2

## Acceptance criteria
- [x] S4-3 registry/roadmap status matches implemented evidence (no overclaim beyond archive replay).
- [x] S6-1 registry/roadmap status matches implemented partial slice (no raw-data p-value recomputation / no model call claimed).
- [x] Task registry validates after reconciliation.

## Evidence
- S4-3:  + '`src/nova/archive.py`' +  provides  + '`replay_archive_finding`' + / + '`replay_archive_execution`' + ;  + '`docs/changes/S4-3.md`' +  STATUS: complete;  + '`python3 -m unittest tests.test_archive_bridge`' +  -> 23 tests OK on Codespace ( + '`humble-invention-97xqqwggw5jv37w9r`' + , 2026-12-29). Updated registry/roadmap to DONE (bounded archive-bytes replay; not scientific-truth/authorship proof).
- S6-1:  + '`src/nova/catalog.py`' +  /  + '`tools/op_catalog.py`' +  implement deterministic catalog + proposal validation/derivation replay;  + '`docs/changes/S6-1.md`' +  STATUS: partial;  + '`python3 -m unittest tests.test_operation_catalog`' +  -> 10 tests OK. Updated registry/roadmap to partial (derivation replay only;  + '`p_values_recomputed=false`' + ; no raw-data recomputation/execution/model call).
- Validation:  + '`python3 scripts/nova_orchestrator.py --registry docs/orchestration/task-registry.json validate`' +  -> ok.

## Limits
- Documentation/registry reconciliation only; no runtime behavior changed.
- S4-2 remains partial (explicit bridge, no graph inference / digest-only archive replay claim).
- S6-1 remains partial.

STATUS: complete
