# Independent architecture and security review checklist (U16-6)

Status: checklist/template ready; independent external review not yet performed.

## Required review areas
- Architecture: module boundaries, capability model, determinism claims, backend parity.
- Security: sandbox escape surface, capability enforcement, input validation/fuzzing, dependency/SBOM, release signing.
- Evidence: reproducible test commands, receipt/proof verification, known limitations.

## Required deliverable from independent reviewer
- Reviewer identity/affiliation (or declared independence).
- Commit/release reviewed.
- Findings with severity, reproduction, affected components.
- Disposition: fixed / accepted risk / false positive.
- Signed or attributable report artifact.

## Current internal evidence (not an independent review)
- In-repo tests include sandbox/fuzz/escape checks (`tests/test_fuzz_sandbox_escape.py`).
- Supply chain tooling exists (`tools/nova_sbom.py`, `tools/nova_release_check.py`).
- This checklist does not satisfy the "independent" requirement.
