# U15-5 cross-runner evidence (template)

This documents the required evidence for U15-5 (compare outputs across independent environments).

## Workflow template
- `tools/ci-bootstrap-compare.yml` — move to `.github/workflows/bootstrap-compare.yml` (maintainer with workflow permission).

## What it does
- Runs on Linux/macOS/Windows runners.
- Installs Rust + Python.
- Runs `python tools/nova_bootstrap.py rebuild --json` (builds subset with Rust compiler, executes NOVA subset, compares normalized reports).
- Uploads per-runner report artifacts.

## Evidence required to mark U15-5 complete
- CI run links for all three OS runners on same commit.
- Uploaded normalized reports showing identical comparison result.
- Any difference must be investigated (not waived).

Status: template only; not executed as CI workflow in-repo due workflow-path permission.
