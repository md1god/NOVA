# AUDIT-RECEIPTS-1

## Acceptance criteria
- [x] Generated receipt JSON audited via project verifier (not line-read).
- [x] `nova.receipt.verify_receipt` returns 0 errors for the receipt.
- [x] `docs/audit/LEDGER.tsv` updated with verification evidence.
- [x] Batch size >= 1500 lines.

## Evidence
- File: `examples/experiments/quran-explore/stage1_discovery.receipt.json` (12710 lines)
- `PYTHONPATH=src python3 -c "..."` => `errors 0`, `format nova.receipt/0.1`

STATUS: complete
