# NOVA Security Baseline — 2026-12-26

## Scope and method

This is a repository-configuration and source-tree review of `md1god/NOVA` performed against the GitHub default branch on 2026-12-26. It is not a penetration test, a complete source-code audit, or proof that the repository is free of vulnerabilities.

Reviewed:
- Repository metadata and default-branch protection metadata.
- The recursive Git tree (470 paths).
- `.github/dependabot.yml`.
- All workflow filenames present in `.github/workflows/`.
- `.github/workflows/autopilot.yml`.
- `.github/workflows/tests.yml`.
- `.github/workflows/ci-failure-recovery-trigger.yml`.
- `.github/workflows/repository-maintenance-trigger.yml`.
- `pyproject.toml`.
- Relevant control flow in `tools/autopilot.py`.

Baseline commit: `b604da18b52f327b790d89c265698a2eff76467d`.

## Verified observations

### Existing controls

- Dependabot configuration exists and schedules weekly updates for `github-actions` and `pip`, with a seven-day default cooldown and a limit of five open PRs per ecosystem.
- The main test workflow runs the unit suite and NOVA conformance checks on Python 3.10, 3.12, and 3.13.
- The inspected test workflow sets repository permissions to `contents: read`; its Pages deployment job receives the additional Pages and OIDC permissions it needs.
- The inspected workflows pin their referenced third-party actions to full commit SHAs.
- `pyproject.toml` declares no third-party runtime dependencies.
- The current tree contains no obvious Dockerfile, Terraform, Kubernetes/Helm, or dependency lockfile paths.
- The recursive tree contains 470 paths at the baseline commit.

### Gaps confirmed from repository metadata/tree

- The `main` branch metadata reports `protected: false` and branch protection disabled.
- The repository rulesets endpoint returned an empty list.
- No CodeQL workflow is present in `.github/workflows/`.
- No local Trivy, Checkov, zizmor, or OpenSSF Scorecard workflow is present in NOVA's own workflow directory. However, NOVA's `.github/workflows/repository-maintenance-trigger.yml` calls the shared `md1god/MD-automation` reusable workflow at immutable commit `a81d29d05dc6ce1d7ab338f5cc95afcbdba91602`. That shared workflow already runs actionlint, zizmor, Trivy (vulnerability/misconfiguration/secret scanners), and detected project checks; it also opens a PR for safe zizmor fixes on non-PR events. Therefore these scanners are part of NOVA's current automation through a central reusable workflow, even though their implementation is not stored in NOVA.
- The repository does have an existing Dependabot configuration; it should be retained rather than duplicated.

### Existing NOVA Autopilot behavior and Cyber Guardian boundary

The current `.github/workflows/autopilot.yml` grants the job:
- `contents: write`
- `actions: write`
- `checks: read`

It supplies the workflow token to the autopilot process as `GH_TOKEN`, and the workflow description explicitly says passing tasks are merged automatically.

The inspected `tools/autopilot.py` contains:
- A PR path that invokes `gh pr merge <branch> --squash` after its configured checks.
- A dispatch path described as fast-forwarding `main` to the tested commit after CI completes.

This is an existing NOVA automation behavior, not by itself evidence of a vulnerability or an instruction to disable Autopilot. The Cyber Guardian requirement is separation of authority: Guardian scanners and remediation agents must not receive merge permissions or alter this workflow. NOVA's existing Autopilot must continue operating as configured unless the owner separately requests a change.

Important mitigating detail: `child_env()` explicitly removes `GH_TOKEN` and `GITHUB_TOKEN` from the OpenCode agent subprocess environment. The workflow still retains the token in the orchestrator process, which performs GitHub operations.

**Required follow-up:** preserve the current Autopilot behavior. Review its execution boundaries for security, but do not disable, pause, gate, or rewrite its automatic merge path as part of Cyber Guardian. Keep Guardian's own scan/remediation identity separate and without merge or Actions-management permissions.

## Items not verified

The connector review did not establish the live state of:
- Secret Scanning and Push Protection settings.
- Code Security / CodeQL entitlement and alert inventory.
- Dependabot alert inventory.
- Organization/account-level Actions policies and allowed-action restrictions.
- Environment protection rules and deployment reviewers.

Absence of a workflow file is not proof that a GitHub security feature is unavailable or disabled. These items require an authenticated settings review in GitHub.

## Prioritized remediation plan

1. **P0 — Authority separation:** keep NOVA Autopilot operating as configured; do not grant the Cyber Guardian scanner/remediation agent merge or Actions-management permissions, and do not let Guardian block the existing automation.
2. **P1 — Branch governance:** enable a ruleset for `main` requiring pull requests and required CI checks; block force pushes and deletion. Confirm the owner can still administer the rule.
3. **P1 — Code scanning:** enable CodeQL for the Python codebase and publish SARIF results to GitHub code scanning.
4. **P1 — Secret protection:** verify Secret Scanning and Push Protection; rotate any credential found in repository history before merely closing an alert.
5. **P1 — Workflow security:** run zizmor against all GitHub Actions workflows and review each finding.
6. **P2 — Infrastructure scanning:** add Trivy filesystem/config scanning now; add Checkov only when IaC manifests are introduced.
7. **P2 — Supply-chain posture:** add OpenSSF Scorecard and retain Dependabot's current weekly cadence.
8. **P2 — Automated remediation:** use GitHub-native Dependabot security PRs and eligible CodeQL Autofix capabilities. Keep infrastructure findings report-only until a native, testable remediation path is available.

## Acceptance criteria for the NOVA pilot

- All security scans run on pull requests and on a scheduled cadence.
- Workflow permissions are least-privilege and declared per job.
- Third-party Actions are pinned to full commit SHAs.
- Security findings include severity, affected path, scanner, and remediation guidance.
- Automated fixes are committed only to a dedicated branch and opened as a draft PR.
- The PR must pass the existing NOVA test/conformance matrix and the security scans.
- Cyber Guardian components may not merge PRs or push to `main`; NOVA's pre-existing Autopilot workflow remains separate and unchanged.
- No production secrets are exposed to scanners or AI agents.
- The baseline report distinguishes verified results from settings that remain unverified.

## Change control

This document records findings and a proposed plan only. It does not change existing workflows, branch protection, secrets, repository settings, or the `main` branch.
