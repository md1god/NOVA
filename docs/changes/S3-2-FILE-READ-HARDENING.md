# S3-2-FILE-READ-HARDENING

## Acceptance criteria
- [x] File.Read fail-closed hardening tests added for empty/NUL path, bool max_bytes type rejection, max_bytes over runtime max_array_length, and symlink scope root rejection.
- [x] Existing S3-2 File.Read behavior remains green (scoped grant, traversal/symlink/absolute rejection, bounds, pybackend parity, wasm reject).
- [x] Registry/roadmap status reconciled to PARTIAL (File.Read implemented/tested; Audio.Read + broader C8 scope/expiry wire format still blocked).

## Evidence
- Codespace `humble-invention-97xqqwggw5jv37w9r` (`/workspaces/NOVA`), branch `agent/cs/s3-2-file-read-hardening`.
- `PYTHONPATH=src python3 -m unittest tests.test_file_audio_effects -v` -> 22 tests OK.

## Limits
- File.Read only. Audio.Read and broader C8 scope/expiry wire format remain blocked by spec deps (S1-4/types, C8 lifecycle wiring).
- S3-2 remains partial.

STATUS: partial