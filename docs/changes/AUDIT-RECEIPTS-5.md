# AUDIT-RECEIPTS-5

## Acceptance criteria
- [x] Generated receipt JSON files audited via project verifier (not line-read).
- [x] `nova.receipt.verify_receipt` returns 0 errors for each receipt.
- [x] `docs/audit/LEDGER.tsv` updated with verification evidence.
- [x] Batch size >= 1500 lines.

## Evidence
- `examples/experiments/quran-explore/stage2_holdout.receipt.json` (1889 lines) => `errors 0`, `format nova.receipt/0.1`
- `examples/experiments/iris.receipt.json` (1248 lines) => `errors 0`, `format nova.receipt/0.1`

STATUS: complete
