# Autopilot workflow hardening proposal (not applied)

This is a proposed patch for `.github/workflows/autopilot.yml`. It was **not** applied because this environment must not edit `.github/workflows/*`.

## What to change

1. **Narrow permissions** to the minimum the job needs.
   - Keep `contents: write` and `pull-requests: write` (autopilot commits/pushes and opens PRs).
   - Keep `checks: read` only if the script reads checks.
   - Drop `actions: write` unless a confirmed step dispatches/cancels workflows.

2. **Pass only needed secrets**.
   - Keep `GH_TOKEN: ${{ github.token }}`.
   - Pass provider secrets only when the selected model/provider needs them; do not blanket-export every provider key to the run step.
   - Prefer one explicit secret per configured provider path (e.g. `CODEX_AUTH_JSON` for Codex CLI plan auth, or `OPENAI_API_KEY` only when an OpenAI API model is selected) instead of exporting all keys.

## Proposed diff (review before applying)

```diff
 permissions:
   contents: write
-  actions: write
   pull-requests: write
   checks: read
```

```diff
       - name: Run the autopilot
         env:
           GH_TOKEN: ${{ github.token }}
-          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
-          GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}
-          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
-          GOOGLE_GENERATIVE_AI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
-          DEEPSEEK_API_KEY: ${{ secrets.DEEPSEEK_API_KEY }}
-          MISTRAL_API_KEY: ${{ secrets.MISTRAL_API_KEY }}
-          OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
-          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
-          CODEX_AUTH_JSON: ${{ secrets.CODEX_AUTH_JSON }}
+          # Pass only the secret(s) required by the configured AUTOPILOT_MODELS /
+          # CODEX_AUTOPILOT_MODELS. Examples:
+          CODEX_AUTH_JSON: ${{ secrets.CODEX_AUTH_JSON }}
+          # OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}   # only if selected
+          # GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}   # only if selected
           CODEX_AUTOPILOT_MODELS: ${{ vars.CODEX_AUTOPILOT_MODELS }}
           AUTOPILOT_MODELS: ${{ vars.AUTOPILOT_MODELS }}
```

## Notes / caution

- Do not apply the secret removal blindly: confirm which provider the live `AUTOPILOT_MODELS` / `CODEX_AUTOPILOT_MODELS` vars select, then keep only those secrets.
- If a future model selection needs a different provider, add that single secret in the same PR.
- `actions: write` should be removed only after confirming no step uses workflow-dispatch/cancel APIs.
