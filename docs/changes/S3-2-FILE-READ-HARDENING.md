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


## 2026-12-30: descriptor-relative File.Read hardening

`read_file_bytes` keeps the existing lexical and resolved-path preflight for diagnostics, then performs the actual open by walking the granted root and each requested directory component relative to open directory descriptors with `O_DIRECTORY | O_NOFOLLOW`. The final component is opened with `O_NOFOLLOW | O_NONBLOCK`, checked with `fstat` to be a regular file, and read with a strict `max_bytes + 1` bound. Regression tests replace either the final file or an intermediate directory with a symlink immediately after preflight; the descriptor walk rejects both without following the link. On hosts lacking `dir_fd`, `O_NOFOLLOW`, or `O_DIRECTORY`, File.Read fails closed; this is not a claim of an OS sandbox.

STATUS: partial
