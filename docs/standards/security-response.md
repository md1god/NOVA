# NOVA security response process (v0.1)

**Status:** published process document, 2026-12-31. It describes how security
reports against NOVA are handled. It is a best-effort open-source process, not
a commercial support contract; no bug bounty or payment is offered. Versioning
and change control are in [`governance.md`](governance.md).

## 1. Scope

In scope: memory and type-safety defects in the compiler/runtime; validator
bypasses; digest, receipt, proof, or signature verification flaws; sandbox or
capability escapes; WASM/FFI boundary bugs; secret leakage in tooling or CI;
supply-chain compromise; denial-of-service in parsing/validation where
bounded; and agent-protocol flaws that cross declared trust boundaries.
Out-of-scope reports include social engineering, spam, physical attacks,
testing against third-party deployments without permission, and findings that
only restate documented non-claims (for example that SHA-256 digests do not
authenticate authors or that proof artifacts are not proof checkers).

## 2. How to report

1. **Preferred:** use GitHub private vulnerability reporting for
   `md1god/NOVA` (Repository Security → Report a vulnerability). Include the
   affected version or commit, a minimal reproduction, impact, and any
   suggested fix. Attach logs only after removing credentials and personal
   data.
2. **If private reporting is unavailable:** open a minimal public issue that
   asks the maintainers for a private channel, without vulnerability details,
   exploit payloads, or attack steps. Do not publish details in an issue, pull
   request, discussion, or social post before coordinated disclosure.
3. **Never send secrets in a report:** redact API keys, tokens, cookies, and private keys.
   If a credential may have been exposed, say which credential
   type was exposed and rotate it immediately; do not paste the value. The
   project will not ask a reporter to paste a live secret into an issue.
4. Reports are handled by maintainers. The reporter is credited in the
   advisory unless they ask to remain anonymous.

## 3. Severity and response targets

Targets are best-effort and measured from receipt of a complete report. A
report is triaged once reproducible and its severity is set by impact, not by
reporter-supplied rating.

| Severity | Examples | Acknowledge | Initial assessment | Fix or mitigated release target |
|---|---|---|---|---|
| Critical | Capability/sandbox escape, remote code execution, validator bypass enabling memory corruption, verified signature/proof bypass, actively exploited secret leak | 1 business day | 3 business days | 7 calendar days |
| High | Integrity bypass of receipts/proofs/artifacts in a stated trust model, serious unbounded resource exhaustion, supply-chain compromise, broad secret exposure | 3 business days | 10 business days | 30 calendar days |
| Medium | Information leak, bounded DoS, path-scope or policy bypass requiring unusual local conditions | 3 business days | 10 business days | 90 calendar days |
| Low | Defense-in-depth hardening, minor leakage, issues with no direct security impact on documented contracts | 5 business days | 15 business days | Next scheduled release |

If a report is out of scope or a non-issue, the maintainers explain why in
the private report. If the assessment needs more information, the clock for
the remaining targets restarts when the requested information arrives.

## 4. Handling lifecycle

1. **Acknowledge and triage:** confirm receipt within the target above, assign
   a severity, and record a private tracking issue. Do not merge a public fix
   before coordinated disclosure unless exploitation is active.
2. **Fix and test:** prepare the fix with a regression test and a negative test
   that fails before the fix. Run the full suite and security checks. Fix the
   root cause in the lowest shared layer rather than only blocking one input.
3. **Coordinate disclosure:** agree on a disclosure date with the reporter.
   The default coordinated disclosure deadline is **90 days after the
   report**, or sooner if a fixed release ships. The deadline may be shortened
   for active exploitation or extended by mutual agreement when a fix is
   demonstrably close and users are not at elevated risk; extensions are
   recorded in the advisory.
4. **Publish an advisory:** once a fix or mitigation is available, publish a
   GitHub Security Advisory naming affected and fixed versions, impact,
   workarounds, credit, and the CVE identifier if one is assigned. Fixed
   releases MUST NOT be published silently without an advisory when users are
   expected to upgrade for security.
5. **Post-incident review:** after remediation, record root cause, detection
   gap, and follow-up changes in the decision register or change note. Revoke
   and rotate any credential that was exposed; deleting a secret from the tip
   of a branch is not enough because git history and logs may retain it.

## 5. Secrets and supply-chain rules

- API keys, tokens, and private keys MUST NOT be committed to the repository,
  embedded in tests, or passed as command-line arguments where they appear in
  logs. Use short-lived environment credentials injected by the host.
- If a secret is exposed in git, an issue, a log, or a build artifact,
  rotate it first. Rotating means revoking the old value at the provider, not only
  editing the file that contained it.
- CI runs least-privilege tokens with read-only defaults where possible.
  Dependency and workflow updates are reviewed like code changes; generated
  artifacts and test expectations are never rewritten to make a failing
  security check pass.
- Automated security findings (GitGuardian, secret scanning, dependency
  alerts, read-only security audit jobs) are triaged like reports. A failing
  check is fixed or documented as a false positive in the PR, never disabled
  to merge.

## 6. Safe harbor

Good-faith research that respects this process and avoids privacy violations,
data destruction, service disruption, and testing against other users' or
third parties' systems will not be pursued by the project. Keep proofs of
concept minimal, stop once you have demonstrated impact, and report promptly.
This document does not create legal obligations beyond the project's
open-source licenses and public commitments.
