# Codex CLI backend for the NOVA autopilot

STATUS: partial

- Added the official OpenAI Codex CLI alongside the existing OpenCode CLI in the manual GitHub Actions workflow. Codex CLI is pinned to `@openai/codex@0.180.0`; OpenCode remains pinned to `opencode-ai@1.19.6`.
- Added Codex model IDs under the `codex/` namespace. The default candidates are `gpt-5.3-codex`, `gpt-5.2-codex`, and `gpt-5.1-codex-mini`; configure `CODEX_AUTOPILOT_MODELS` as a repository variable to select a different list. Each candidate must pass the existing real-file edit probe before it can author or review.
- Codex runs through `codex exec --json` with a named `nova_autopilot` permission profile: the task worktree is writable, the task home (including `CODEX_HOME`) is denied to agent tools, network access is disabled, and shell-command environment filtering is enabled. The structured JSONL result is parsed for the final agent message. OpenCode's existing permission model and provider list remain intact.
- The Codex backend requires a ChatGPT-plan CLI auth file supplied as the `CODEX_AUTH_JSON` repository secret (the contents of the authenticated CLI `auth.json`); it does not accept or pass `OPENAI_API_KEY` to the Codex process. The auth file and permission profile are written with no-follow file operations into a per-task `CODEX_HOME` with mode `0600`, rather than exported as environment variables. The Codex process receives no provider API keys, and nested token strings are redacted from both logs and returned agent text.
- Existing configured `AUTOPILOT_MODELS` are preserved and Codex candidates are appended, rather than the configured OpenCode list suppressing Codex discovery. The default execution budget remains 300 minutes.
- An explicit `/run-autopilot` issue/PR comment from the repository owner can now trigger the same main-only workflow; the existing repository opt-in remains mandatory. This is a controlled dispatch path because the connected GitHub action surface cannot invoke `workflow_dispatch` directly.
- Merge remains gated by main checks, the real edit probe, two distinct model reviewers, task-scope checks, and the existing CI commit identity check. The reviewer quorum has not been relaxed.

Validation pending: GitHub Actions CI for this PR. A ChatGPT Codex CLI credential must be configured in GitHub repository secrets as `CODEX_AUTH_JSON` before Codex candidates can pass preflight. API-key-only Codex authentication is intentionally not enabled. This repository change does not inspect or alter repository secrets.
