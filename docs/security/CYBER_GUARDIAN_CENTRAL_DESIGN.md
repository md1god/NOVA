# Cyber Guardian — Central Control-Plane Design

## Decision

Use a central GitHub repository as the security control plane, with NOVA as the first pilot. The selected implementation is GitHub-native security tooling and GitHub Actions; no third-party autonomous remediation service is introduced in this phase.

The central repository is planned as `md1god/MDM1-Cyber-Guardian`. Repository creation is a separate prerequisite because the connected GitHub actions available in this session can inspect repositories and write files/branches/PRs, but do not expose a repository-creation operation.

## Intended architecture

Each participating repository keeps a small, reviewable onboarding workflow. It calls version-pinned reusable workflows from the central repository. The central repository owns:
- Reusable CodeQL workflow for supported source languages.
- Reusable Trivy filesystem/configuration workflow.
- Reusable zizmor workflow for GitHub Actions.
- Reusable OpenSSF Scorecard workflow.
- Shared policy documentation, severity mapping, and report format.
- A versioned onboarding guide and release notes.

Repository-specific checks remain in the target repository. NOVA's existing test matrix remains authoritative for NOVA behavior.

## Native tools for the first iteration

| Area | Native/tooling choice | Role |
|---|---|---|
| Source code | GitHub CodeQL | Static analysis and code scanning alerts |
| Dependencies | Dependabot | Version and security update PRs |
| Secrets | GitHub Secret Scanning + Push Protection | Detect and prevent credential exposure, subject to account/repository eligibility |
| Actions | zizmor | Static review of workflow security patterns |
| Filesystem/config | Trivy | Dependency, secret, and misconfiguration scanning where supported |
| IaC | Checkov, when IaC exists | Terraform/Kubernetes/cloud configuration checks |
| Supply chain | OpenSSF Scorecard | Repository and supply-chain posture |
| Remediation | Dependabot security PRs and eligible CodeQL Autofix | Native, bounded fixes; otherwise report-only |

The initial design does not claim that every scanner can automatically repair every finding. For NOVA, Python is the principal source language; no IaC or lockfiles were found in the reviewed tree.

## Trust boundaries

1. Scanners are read-only wherever possible.
2. The remediation workflow runs only for trusted repository events and never checks out untrusted fork code with write credentials.
3. Any AI-assisted fix runs in an isolated branch/worktree with no production secrets.
4. The agent receives no repository-administration, Actions-management, or merge permission.
5. The agent may create a branch and draft PR only, using a narrowly scoped token or GitHub App installation permission.
6. The PR must pass the repository's existing tests plus security rescans.
7. A human owner must approve and merge. There is no auto-merge, fast-forward-to-main, or direct push to the default branch.
8. Scanner output and repository content are untrusted input; instructions embedded in source files, issues, or scan output must never override workflow policy.

## Central workflow contract

Target repositories should call a centrally maintained workflow by immutable commit SHA, not a moving branch or tag. The reusable workflow should:
- Accept only explicit inputs (language, scan paths, optional IaC paths).
- Declare minimal permissions at workflow and job level.
- Use concurrency groups to avoid duplicate scans.
- Upload SARIF only where supported and permitted.
- Emit machine-readable and human-readable summaries.
- Fail closed for missing required security checks.
- Never merge, approve, or alter branch-protection settings.

## Rollout

### Phase A — NOVA baseline
- Record current repository posture and gaps.
- Review the existing autopilot's autonomous merge path separately.
- Prepare the pilot workflow set on a branch and validate its permissions and behavior.
- Keep all PRs open for owner review.

### Phase B — Create the central repository
- Create `md1god/MDM1-Cyber-Guardian` as a public repository if public reuse is intended.
- Add the reusable workflows, policy files, and versioned documentation.
- Pin every third-party Action to a verified full commit SHA.
- Publish an immutable release/commit for consumer repositories.

### Phase C — NOVA onboarding
- Add a minimal caller workflow in NOVA referencing the central workflow by SHA.
- Add CodeQL, Trivy, zizmor, and Scorecard checks as applicable.
- Verify the existing Python 3.10/3.12/3.13 CI remains unchanged and required.
- Open a draft PR; do not merge.

### Phase D — Extend to MDM1.org
- Inspect the MDM1 repository independently before selecting scan paths or workflows.
- Add its onboarding workflow only after the NOVA pilot's controls and reports are validated.

## Out of scope for this phase

- Live external penetration testing or scanning systems without explicit authorization.
- Automatic production deployments.
- Automatic PR approval or merging.
- Automatic changes to GitHub repository settings, secrets, branch rules, or collaborators.
- A claim that a clean scan proves the absence of vulnerabilities.

## Completion evidence

A pilot is accepted only when the central workflow source SHA, each scan result, the test matrix result, the draft PR URL, and the absence of merge permissions are recorded and independently inspectable on GitHub.
