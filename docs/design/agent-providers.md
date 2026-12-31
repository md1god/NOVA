# Agent provider adapters (U14-3)

`src/nova/agents/providers.py` defines provider-neutral request/response
adapters so NOVA agent envelopes can target Claude Code, Gemini,
OpenAI/Codex, and local OpenAI-compatible servers without vendor lock-in.

## Adapters

| Provider | Transport | Request shape | Response shape |
|---|---|---|---|
| `claude-code` | `cli` | `argv = [command, "-p", prompt, "--output-format", "json"]` with optional `--model`; default command `claude`. No URL, headers, or inline credentials. | JSON object with `result` (string or null), optional `usage`, `model`, `subtype`; `is_error: true` raises an execution-category error. |
| `gemini` | `http` | `POST` to `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` (or explicit endpoint with `{model}` interpolation); body `contents` + optional `generationConfig` (`maxOutputTokens`, `temperature`); optional `x-goog-api-key` header. | `candidates[0].content.parts` text concatenation and `functionCall` tool calls, `finishReason`, `usageMetadata`, `modelVersion`. |
| `openai-codex` | `http` | `POST` to `https://api.openai.com/v1/chat/completions` (or explicit endpoint); body `model`, `messages`, optional `max_tokens`, `temperature`; optional `Authorization: Bearer ...`. | `choices[0].message.content` and `tool_calls` with JSON-string argument decoding, `finish_reason`, `usage`, `model`. |
| `local` | `http` | Same shape as `openai-codex` but an explicit `endpoint` is required. | Same as `openai-codex` with provider `local`. |

Adapters never perform network I/O or start subprocesses. `build_request`
returns a plain request object (`format: nova.provider-request/0.1`, `provider`,
`transport`, `url`, `argv`, `headers`, `body`) that a caller executes
explicitly. `parse_response` normalizes a provider response into
`nova.provider-response/0.1` with `provider`, `text`, `tool_calls`,
`finish_reason`, `model`, and `usage`.

The provider-neutral message is the validated `nova.agent-envelope/0.1`
envelope, serialized as canonical JSON and passed as the prompt (CLI argv) or
inside the provider message body.

## Configuration and credentials

- `validate_provider_config` accepts a closed config object with only
  `provider`, `model`, `endpoint`, `api_key_env`, `max_output_tokens`,
  `temperature`, and `command`, with provider-specific constraints
  (`command` only for `claude-code`; `endpoint` disallowed for `claude-code`
  and required for `local`; `api_key_env` disallowed for `claude-code`).
- Secret-like keys (`api_key`, `apikey`, `token`, `secret`, `password`,
  `authorization`, `credential`, ...) are rejected anywhere in the config, and
  errors never echo the supplied value.
- Endpoints must be absolute `http`/`https` URLs without embedded
  credentials, fragments, whitespace, or control characters.
- `resolve_credential` reads the named environment variable in memory;
  `build_request(..., credential=...)` accepts a bounded credential string in
  memory only. Credentials are never serialized into config, envelopes,
  artifacts, or error messages.
- `build_request_from_env` combines resolution and request construction.

## Custom adapters

`register_adapter(name, adapter, replace=False)` / `unregister_adapter(name)`
allow provider adapters without editing built-ins. Custom adapters must define
callable `build_request` and `parse_response`. Duplicate registration requires
`replace=True`; built-ins cannot be unregistered. `adapter_summary()` reports
formats, built-in providers, transports, limits, and non-claims.

## Limits and non-claims

- No network requests, subprocess execution, retries, streaming, or rate
  limiting. Callers own transport, timeouts, and credential handling.
- Response normalization validates shapes and rejects malformed/oversized
  (`4 MiB`) JSON, non-finite numbers, invalid UTF-8, and invalid tool-call
  arguments.
- Shape compatibility is not a claim of semantic equivalence across providers.
- Claude Code CLI authentication is delegated to the CLI; the adapter does not
  inspect or store its credentials.
