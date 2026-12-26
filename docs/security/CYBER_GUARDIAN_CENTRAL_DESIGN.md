# Cyber Guardian — Central Control-Plane Design

## Decision

Use a central GitHub repository as the security control plane, with NOVA as the first pilot. The selected implementation is GitHub-native security tooling and GitHub Actions; no third-party autonomous remediation service is introduced in this phase.

Repository discovery found that `md1god/MD-automation` already acts as a central reusable-workflow repository. NOVA calls its shared repository-maintenance workflow at pinned commit `a81d29d05dc6ce1d7ab338f5cc95afcbdba91602`, which already runs actionlint, zizmor, Trivy, and project checks. The preferred next step is to extend and harden this existing central repository rather than create a duplicate `MDM1-Cyber-Guardian` repository. A separate dedicated repository remains an option only if the owner explicitly prefers separation.

## Intended architecture

Each participating repository keeps a small, reviewable onboarding workflow. It calls version-pinned reusable workflows from the central repository. The central repository owns:
- Reusable CodeQL workflow for supported source languages (not present in the reviewed NOVA workflows or the inspected shared maintenance workflow).
- Harden the existing reusable Trivy filesystem/configuration and zizmor scans instead of duplicating them.
- Reusable OpenSSF Scorecard workflow.
- Optional Checkov workflow when repositories contain IaC.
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

The initial design does not claim that every scanner can automatically repair every finding. For NOVA, Python is the principal source language; no IaC or lockfiles were found in the reviewed tree. The existing shared maintenance workflow currently provides Trivy and zizmor coverage, but its scanner and test steps are report-oriented because failures are configured to continue; converting selected checks into required gates is a separate, measured hardening step.

## Existing central automation and integration boundary

The current `md1god/MD-automation` repository contains `.github/workflows/auto-merge.yml`, scheduled every ten minutes. It can squash-merge eligible non-draft PRs authored by the repository owner or Dependabot when checks have completed successfully, the PR is mergeable, and no `hold` label or `[hold]` title marker is present. This is an existing automation path and is recorded here as an architectural dependency, not as authorization to disable or rewrite it. Cyber Guardian must preserve this intended automation: its scanners and remediation agent must use separate, least-privilege permissions and must not cancel, block, approve, or merge through the existing Autopilot/auto-merge path. No settings or workflows in MD-automation were changed during this audit.

## Trust boundaries

1. Scanners are read-only wherever possible.
2. The remediation workflow runs only for trusted repository events and never checks out untrusted fork code with write credentials.
3. Any AI-assisted fix runs in an isolated branch/worktree with no production secrets.
4. The Cyber Guardian scanner/remediation agent receives no repository-administration, Actions-management, or merge permission.
5. The Guardian agent may create a dedicated branch and draft PR only, using a narrowly scoped token or GitHub App installation permission.
6. Guardian-generated changes must pass the repository's existing tests plus security rescans.
7. Cyber Guardian must not change, disable, pause, or interfere with NOVA's existing Autopilot or MD-automation auto-merge behavior. Existing automation continues under its own workflow and permissions; Guardian does not inherit its merge authority.
8. Scanner output and repository content are untrusted input; instructions embedded in source files, issues, or scan output must never override workflow policy.

## Central workflow contract

Target repositories should call a centrally maintained workflow by immutable commit SHA, not a moving branch or tag. The reusable workflow should:
- Accept only explicit inputs (language, scan paths, optional IaC paths).
- Declare minimal permissions at workflow and job level.
- Use concurrency groups to avoid duplicate scans.
- Upload SARIF only where supported and permitted.
- Emit machine-readable and human-readable summaries.
- Fail closed for missing required security checks.
- The Cyber Guardian workflow itself must never merge, approve, or alter branch-protection settings; it must coexist with existing Autopilot automation without disabling or blocking it.

## Rollout

### Phase A — NOVA baseline
- Record current repository posture and gaps.
- Review the existing autopilot's autonomous merge path separately.
- Prepare the pilot workflow set on a branch and validate its permissions and behavior.
- Keep Cyber Guardian-generated remediation PRs in draft; do not alter the existing Autopilot merge lifecycle.

### Phase B — Harden the existing central workflow repository
- Review `md1god/MD-automation` as the current central control-plane candidate.
- Separate read-only PR scanning from write-capable scheduled maintenance jobs.
- Make selected scanner/test checks fail closed only after baseline runs and false-positive review.
- Add CodeQL and Scorecard reusable workflows; retain Trivy and zizmor rather than duplicating them.
- Pin every third-party Action to a verified full commit SHA and have consumer repositories pin the reusable workflow to an immutable commit.

### Phase C — NOVA onboarding
- NOVA already calls the central maintenance workflow from `MD-automation`; retain that integration.
- Add a CodeQL caller workflow and Scorecard integration; do not add duplicate Trivy/zizmor workflows.
- Reduce PR scan permissions to read-only and keep the safe-fix job isolated from PR events.
- Verify the existing Python 3.10/3.12/3.13 CI remains unchanged and required.
- Open a draft PR; do not merge.

### Phase D — Extend to MDM1.org
- Inspect the MDM1 repository independently before selecting scan paths or workflows.
- Add its onboarding workflow only after the NOVA pilot's controls and reports are validated.

## Out of scope for this phase

- Live external penetration testing or scanning systems without explicit authorization.
- Automatic production deployments.
- Automatic PR approval or merging by Cyber Guardian itself; this restriction does not disable or replace the repository's existing Autopilot/auto-merge workflow.
- Automatic changes to GitHub repository settings, secrets, branch rules, or collaborators.
- A claim that a clean scan proves the absence of vulnerabilities.

## Completion evidence

A pilot is accepted only when the central workflow source SHA, each scan result, the test matrix result, and the draft PR URL are recorded and independently inspectable on GitHub. The evidence must also confirm that Cyber Guardian itself has no merge permissions and that the existing Autopilot path remains intact.
