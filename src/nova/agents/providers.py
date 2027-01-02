"""Provider-neutral model adapters for NOVA agent workflows (U14-3).

Adapters translate the provider-neutral ``nova.agent-envelope/0.1`` message into
provider-specific request shapes for Claude Code, Gemini, OpenAI/Codex, and
local OpenAI-compatible servers, and normalize provider responses back into one
closed result shape. They never perform network I/O or invoke a subprocess:
callers execute the returned request explicitly.

Secrets are not stored in provider config. A config may name an environment
variable (``api_key_env``) from which a caller resolves a credential in memory;
the credential is never serialized into envelopes, artifacts, logs, or errors.
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
from typing import Any, Mapping
from urllib.parse import urlsplit, urlunsplit

from ..agent_protocol import canonical_json_bytes, validate_envelope
from ..errors import ErrorCategory, ErrorCode, NovaError

PROVIDER_REQUEST_FORMAT = "nova.provider-request/0.1"
PROVIDER_RESPONSE_FORMAT = "nova.provider-response/0.1"
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_REQUEST_BODY_BYTES = 1 * 1024 * 1024
DEFAULT_OPENAI_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_CLAUDE_COMMAND = "claude"

PROVIDER_FIELDS = frozenset(
    {"provider", "model", "endpoint", "api_key_env", "max_output_tokens", "temperature", "command"}
)
FORBIDDEN_CONFIG_KEYS = frozenset(
    {"apikey", "api_key", "token", "secret", "password", "authorization", "credential", "credentials"}
)
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ENV_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_COMMAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_ALLOWED_API_KEY_ENVS: dict[str, set[str]] = {
    "gemini": {"GEMINI_API_KEY", "GOOGLE_API_KEY"},
    "openai-codex": {"OPENAI_API_KEY"},
    "local": {"LOCAL_API_KEY", "OPENAI_API_KEY"},
}
_ALLOWED_ENDPOINT_KEYS = frozenset(
    {"provider", "model", "endpoint", "api_key_env", "max_output_tokens", "temperature", "command"}
)


def _fail(where: str, message: str, *, unsupported: bool = False) -> None:
    code = ErrorCode.UNSUPPORTED_BACKEND if unsupported else ErrorCode.INVALID_INPUT
    category = ErrorCategory.UNSUPPORTED if unsupported else ErrorCategory.VALIDATION
    raise NovaError(
        f"{where}: {message}",
        code=code,
        category=category,
        payload={"where": where},
    )


def _execution_fail(where: str, message: str) -> None:
    raise NovaError(
        f"{where}: {message}",
        code=ErrorCode.PRECONDITION_FAILED,
        category=ErrorCategory.EXECUTION,
        payload={"where": where},
    )


def _token(value: Any, pattern: re.Pattern[str], where: str, name: str) -> str:
    if type(value) is not str or not pattern.fullmatch(value):
        _fail(where, f"{name} must match {pattern.pattern}")
    return value


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def validate_endpoint(endpoint: Any, where: str = "config.endpoint") -> str:
    """Validate an explicit https endpoint (http allowed only for localhost)."""
    if type(endpoint) is not str or not endpoint or len(endpoint) > 2048:
        _fail(where, "endpoint must be a bounded URL string")
    if any(ord(character) < 0x21 for character in endpoint):
        _fail(where, "endpoint must not contain whitespace or control characters")
    try:
        parts = urlsplit(endpoint)
    except ValueError:
        _fail(where, "endpoint is not a valid URL")
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        _fail(where, "endpoint must be an absolute https URL (http only for localhost)")
    # reject invalid port
    try:
        port = parts.port
    except ValueError:
        _fail(where, "endpoint port is invalid")
    if port is not None and not (1 <= port <= 65535):
        _fail(where, "endpoint port is invalid")
    host = parts.hostname.lower()
    if parts.scheme == "http" and host not in _LOCAL_HOSTS:
        _fail(where, "endpoint must use https (http is allowed only for localhost)")
    if parts.username is not None or parts.password is not None:
        _fail(where, "endpoint must not embed credentials")
    if parts.fragment:
        _fail(where, "endpoint must not contain a fragment")
    return endpoint


class _Adapter:
    name = ""

    def build_request(
        self,
        config: dict[str, Any],
        prompt: str,
        envelope_digest: str,
        credential: str | None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    def parse_response(self, response: Any) -> dict[str, Any]:
        raise NotImplementedError


def _base_request(provider: str) -> dict[str, Any]:
    return {
        "format": PROVIDER_REQUEST_FORMAT,
        "provider": provider,
        "transport": None,
        "url": None,
        "argv": None,
        "headers": {},
        "body": None,
    }


def _json_response_object(response: Any, where: str) -> dict[str, Any]:
    if type(response) is dict:
        value = response
    elif isinstance(response, (bytes, bytearray, str)):
        raw = response.encode("utf-8", errors="strict") if isinstance(response, str) else bytes(response)
        if len(raw) > MAX_RESPONSE_BYTES:
            _fail(where, f"provider response exceeds {MAX_RESPONSE_BYTES} bytes")
        try:
            text = raw.decode("utf-8", errors="strict")
            value = json.loads(
                text,
                parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)),
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
            _fail(where, "provider response must be valid UTF-8 finite JSON")
    else:
        _fail(where, "provider response must be a JSON object, bytes, or string")
    if type(value) is not dict:
        _fail(where, "provider response JSON must be an object")
    # Validate JSON-safety and the response budget before deeper parsing.
    try:
        canonical_json_bytes(value, "provider response")
    except NovaError:
        _fail(where, "provider response is not a bounded canonical JSON value")
    return value


def _text_field(value: Any, where: str, *, optional: bool = True) -> str | None:
    if value is None and optional:
        return None
    if type(value) is not str:
        _fail(where, "expected a string")
    return value


def _token_count(value: Any, where: str) -> int:
    if value is None:
        return 0
    if type(value) is int and value >= 0:
        return value
    _fail(where, "token counts must be non-negative integers")


def _tool_call(call: dict[str, Any], where: str) -> dict[str, Any]:
    call_id = call.get("id")
    if call_id is not None:
        _token(call_id, _MODEL_RE, f"{where}.id", "tool call id")
    name = call.get("name")
    if type(name) is not str or not name or len(name) > 128:
        _fail(f"{where}.name", "tool call name must be a bounded non-empty string")
    arguments = call.get("arguments", {})
    if type(arguments) is not dict:
        _fail(f"{where}.arguments", "tool call arguments must be a JSON object")
    canonical_json_bytes(arguments, f"{where}.arguments")
    return {"id": call_id, "name": name, "arguments": copy.deepcopy(arguments)}


def _normalized_response(
    provider: str,
    *,
    text: str | None,
    tool_calls: list[dict[str, Any]] | None = None,
    finish_reason: str | None = None,
    model: str | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
) -> dict[str, Any]:
    return {
        "format": PROVIDER_RESPONSE_FORMAT,
        "provider": provider,
        "text": _text_field(text, "response.text"),
        "tool_calls": list(tool_calls or []),
        "finish_reason": _text_field(finish_reason, "response.finish_reason"),
        "model": _text_field(model, "response.model"),
        "usage": {
            "input_tokens": _token_count(input_tokens, "response.usage.input_tokens"),
            "output_tokens": _token_count(output_tokens, "response.usage.output_tokens"),
        },
    }


def _parse_json_arguments(raw: Any, where: str) -> dict[str, Any]:
    if type(raw) is dict:
        return copy.deepcopy(raw)
    if type(raw) is not str:
        _fail(where, "tool call arguments must be a JSON string or object")
    try:
        value = json.loads(
            raw,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)),
        )
    except (json.JSONDecodeError, ValueError, RecursionError):
        _fail(where, "tool call arguments are not valid finite JSON")
    if type(value) is not dict:
        _fail(where, "tool call arguments must decode to a JSON object")
    return value


class ClaudeCodeAdapter(_Adapter):
    name = "claude-code"

    def build_request(self, config, prompt, envelope_digest, credential):
        if credential is not None:
            _fail("claude-code.credential", "Claude Code uses its own CLI auth; inline credentials are not accepted")
        command = config.get("command", DEFAULT_CLAUDE_COMMAND)
        _token(command, _COMMAND_RE, "config.command", "command")
        argv = [command, "-p", prompt, "--output-format", "json"]
        if "model" in config:
            argv.extend(["--model", config["model"]])
        request = _base_request(self.name)
        request["transport"] = "cli"
        request["argv"] = argv
        return request

    def parse_response(self, response):
        value = _json_response_object(response, "claude-code response")
        if value.get("is_error") is True:
            _execution_fail("claude-code response", "Claude Code reported an error result")
        if "result" not in value:
            _fail("claude-code response", "missing result field")
        text = value["result"]
        if text is not None and type(text) is not str:
            _fail("claude-code response.result", "result must be a string or null")
        usage = value.get("usage", {})
        if type(usage) is not dict:
            _fail("claude-code response.usage", "usage must be an object")
        return _normalized_response(
            self.name,
            text=text,
            finish_reason=value.get("subtype") if type(value.get("subtype")) is str else None,
            model=value.get("model") if type(value.get("model")) is str else None,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
        )


class GeminiAdapter(_Adapter):
    name = "gemini"

    def build_request(self, config, prompt, envelope_digest, credential):
        model = config.get("model")
        if model is None:
            _fail("gemini.model", "gemini requests require an explicit model")
        endpoint = config.get("endpoint", DEFAULT_GEMINI_URL)
        if "{model}" in endpoint:
            endpoint = endpoint.replace("{model}", model)
        endpoint = validate_endpoint(endpoint, "config.endpoint")
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }
        generation: dict[str, Any] = {}
        if "max_output_tokens" in config:
            generation["maxOutputTokens"] = config["max_output_tokens"]
        if "temperature" in config:
            generation["temperature"] = config["temperature"]
        if generation:
            body["generationConfig"] = generation
        headers = {"content-type": "application/json"}
        if credential is not None:
            headers["x-goog-api-key"] = credential
        request = _base_request(self.name)
        request.update({"transport": "http", "url": endpoint, "headers": headers, "body": body})
        return request

    def parse_response(self, response):
        value = _json_response_object(response, "gemini response")
        candidates = value.get("candidates")
        if type(candidates) is not list or not candidates:
            _fail("gemini response", "missing non-empty candidates")
        first = candidates[0]
        if type(first) is not dict:
            _fail("gemini response.candidates[0]", "candidate must be an object")
        content = first.get("content")
        if type(content) is not dict:
            _fail("gemini response.content", "missing content object")
        parts = content.get("parts")
        if type(parts) is not list:
            _fail("gemini response.parts", "missing parts array")
        texts: list[str] = []
        calls: list[dict[str, Any]] = []
        for index, part in enumerate(parts):
            if type(part) is not dict:
                _fail(f"gemini response.parts[{index}]", "part must be an object")
            if "text" in part:
                if type(part["text"]) is not str:
                    _fail(f"gemini response.parts[{index}].text", "text must be a string")
                texts.append(part["text"])
            elif "functionCall" in part:
                call = part["functionCall"]
                if type(call) is not dict:
                    _fail(f"gemini response.parts[{index}].functionCall", "functionCall must be an object")
                calls.append(
                    _tool_call(
                        {"name": call.get("name"), "arguments": call.get("args", {})},
                        f"gemini response.parts[{index}].functionCall",
                    )
                )
        usage = value.get("usageMetadata", {})
        if type(usage) is not dict:
            _fail("gemini response.usageMetadata", "usageMetadata must be an object")
        finish = first.get("finishReason")
        return _normalized_response(
            self.name,
            text="".join(texts) if texts else None,
            tool_calls=calls,
            finish_reason=finish if type(finish) is str else None,
            model=value.get("modelVersion") if type(value.get("modelVersion")) is str else None,
            input_tokens=usage.get("promptTokenCount", 0),
            output_tokens=usage.get("candidatesTokenCount", 0),
        )


class OpenAICodexAdapter(_Adapter):
    name = "openai-codex"

    def build_request(self, config, prompt, envelope_digest, credential):
        model = config.get("model")
        if model is None:
            _fail("openai-codex.model", "OpenAI requests require an explicit model")
        endpoint = validate_endpoint(config.get("endpoint", DEFAULT_OPENAI_URL), "config.endpoint")
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }
        if "max_output_tokens" in config:
            body["max_tokens"] = config["max_output_tokens"]
        if "temperature" in config:
            body["temperature"] = config["temperature"]
        headers = {"content-type": "application/json"}
        if credential is not None:
            headers["authorization"] = f"Bearer {credential}"
        request = _base_request(self.name)
        request.update({"transport": "http", "url": endpoint, "headers": headers, "body": body})
        return request

    def parse_response(self, response):
        value = _json_response_object(response, "openai response")
        choices = value.get("choices")
        if type(choices) is not list or not choices:
            _fail("openai response", "missing non-empty choices")
        first = choices[0]
        if type(first) is not dict:
            _fail("openai response.choices[0]", "choice must be an object")
        message = first.get("message")
        if type(message) is not dict:
            _fail("openai response.message", "missing message object")
        text = message.get("content")
        if text is not None and type(text) is not str:
            _fail("openai response.message.content", "content must be a string or null")
        calls: list[dict[str, Any]] = []
        raw_calls = message.get("tool_calls", [])
        if type(raw_calls) is not list:
            _fail("openai response.tool_calls", "tool_calls must be an array")
        for index, item in enumerate(raw_calls):
            where = f"openai response.tool_calls[{index}]"
            if type(item) is not dict or type(item.get("function")) is not dict:
                _fail(where, "tool call must contain a function object")
            if item.get("type", "function") != "function":
                _fail(where, "only function tool calls are supported")
            function = item["function"]
            calls.append(
                _tool_call(
                    {
                        "id": item.get("id"),
                        "name": function.get("name"),
                        "arguments": _parse_json_arguments(function.get("arguments", "{}"), f"{where}.arguments"),
                    },
                    where,
                )
            )
        usage = value.get("usage", {})
        if type(usage) is not dict:
            _fail("openai response.usage", "usage must be an object")
        finish = first.get("finish_reason")
        return _normalized_response(
            self.name,
            text=text,
            tool_calls=calls,
            finish_reason=finish if type(finish) is str else None,
            model=value.get("model") if type(value.get("model")) is str else None,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )


class LocalAdapter(OpenAICodexAdapter):
    """OpenAI-compatible local server adapter; requires an explicit endpoint."""

    name = "local"

    def build_request(self, config, prompt, envelope_digest, credential):
        if "endpoint" not in config:
            _fail("local.endpoint", "local provider requires an explicit endpoint")
        request = super().build_request(config, prompt, envelope_digest, credential)
        request["provider"] = self.name
        return request

    def parse_response(self, response):
        result = super().parse_response(response)
        result["provider"] = self.name
        return result


_BUILTIN_ADAPTERS: dict[str, _Adapter] = {
    adapter.name: adapter
    for adapter in (
        ClaudeCodeAdapter(),
        GeminiAdapter(),
        OpenAICodexAdapter(),
        LocalAdapter(),
    )
}
_ADAPTERS: dict[str, _Adapter] = dict(_BUILTIN_ADAPTERS)


def list_providers() -> list[str]:
    return sorted(_ADAPTERS)


def register_adapter(name: str, adapter: Any, *, replace: bool = False) -> None:
    """Register a custom provider adapter without editing built-ins."""
    if type(name) is not str or not _MODEL_RE.fullmatch(name):
        _fail("adapter name", "adapter name must be a bounded provider identifier")
    if not callable(getattr(adapter, "build_request", None)) or not callable(
        getattr(adapter, "parse_response", None)
    ):
        _fail("adapter", "adapter must define build_request and parse_response")
    if name in _ADAPTERS and not replace:
        _fail("adapter", f"provider {name!r} is already registered; pass replace=True to replace")
    if name in _BUILTIN_ADAPTERS and not replace:
        _fail("adapter", "built-in adapters cannot be replaced without replace=True")
    _ADAPTERS[name] = adapter


def unregister_adapter(name: str) -> None:
    if name in _BUILTIN_ADAPTERS:
        _fail("adapter", "built-in adapters cannot be unregistered")
    if name not in _ADAPTERS:
        _fail("adapter", f"provider {name!r} is not registered")
    del _ADAPTERS[name]


def _reject_secret_keys(value: Any, where: str) -> None:
    stack = [(value, where)]
    while stack:
        current, path = stack.pop()
        if type(current) is dict:
            for key, item in current.items():
                if type(key) is not str:
                    _fail(path, "config keys must be strings")
                if key.lower() in FORBIDDEN_CONFIG_KEYS:
                    _fail(path, f"secret-like config key {key!r} is not allowed; name an api_key_env instead")
                stack.append((item, f"{path}.{key}"))
        elif type(current) is list:
            for index, item in enumerate(current):
                stack.append((item, f"{path}[{index}]"))


def validate_provider_config(config: Any) -> dict[str, Any]:
    """Validate a closed provider config without accepting inline secrets."""
    if type(config) is not dict:
        _fail("provider config", "config must be an object")
    _reject_secret_keys(config, "provider config")
    provider = config.get("provider")
    if type(provider) is not str or provider not in _ADAPTERS:
        _fail("config.provider", f"provider must be one of {sorted(_ADAPTERS)!r}")
    extra = set(config) - _ALLOWED_ENDPOINT_KEYS
    if extra:
        _fail("provider config", f"unknown fields rejected: {sorted(extra)!r}")
    if "model" in config:
        model = _token(config["model"], _MODEL_RE, "config.model", "model")
        if ".." in model or "/" in model:
            _fail("config.model", "model must not contain '/' or '..'")
    if "api_key_env" in config:
        env_name = _token(config["api_key_env"], _ENV_RE, "config.api_key_env", "api_key_env")
        allowed = _ALLOWED_API_KEY_ENVS.get(provider)
        if allowed is not None and env_name not in allowed:
            _fail("config.api_key_env", f"api_key_env {env_name!r} is not allowed for provider {provider!r}")
    if "max_output_tokens" in config:
        value = config["max_output_tokens"]
        if type(value) is not int or not 1 <= value <= 1_000_000:
            _fail("config.max_output_tokens", "max_output_tokens must be an integer in 1..1000000")
    if "temperature" in config:
        value = config["temperature"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 2:
            _fail("config.temperature", "temperature must be a finite number in 0..2")
    if "endpoint" in config:
        validate_endpoint(config["endpoint"], "config.endpoint")
    if "command" in config:
        _token(config["command"], _COMMAND_RE, "config.command", "command")
        if provider != "claude-code":
            _fail("config.command", "command is only valid for the claude-code provider")
    if provider == "claude-code" and "endpoint" in config:
        _fail("config.endpoint", "claude-code uses the CLI transport and does not accept an endpoint")
    if provider == "claude-code" and "api_key_env" in config:
        _fail("config.api_key_env", "claude-code uses its own CLI authentication; do not name an API key env")
    if provider == "local" and "endpoint" not in config:
        _fail("config.endpoint", "local provider requires an explicit endpoint")
    return copy.deepcopy(config)


def resolve_credential(config: dict[str, Any], environ: Mapping[str, str] | None = None) -> str | None:
    """Resolve an optional credential from the configured environment variable."""
    validated = validate_provider_config(config)
    env_name = validated.get("api_key_env")
    if env_name is None:
        return None
    source = os.environ if environ is None else environ
    value = source.get(env_name)
    if value is None:
        return None
    if type(value) is not str or not value:
        _fail("credential", f"environment variable {env_name} must be a non-empty string")
    if len(value) > 4096 or any(ord(character) < 0x20 for character in value):
        _fail("credential", f"environment variable {env_name} contains invalid credentials")
    return value


def build_request(
    config: dict[str, Any],
    envelope: dict[str, Any],
    *,
    credential: str | None = None,
) -> dict[str, Any]:
    """Build a provider-specific request object; performs no I/O."""
    validated = validate_provider_config(config)
    validated_envelope = validate_envelope(envelope)
    if credential is not None:
        if type(credential) is not str or not credential or len(credential) > 4096:
            _fail("credential", "credential must be a bounded non-empty string")
        if any(ord(character) < 0x20 for character in credential):
            _fail("credential", "credential must not contain control characters")
    prompt = canonical_json_bytes(validated_envelope, "agent envelope").decode("utf-8")
    adapter = _ADAPTERS[validated["provider"]]
    request = adapter.build_request(validated, prompt, validated_envelope["message_id"], credential)
    body = request.get("body")
    if body is not None:
        canonical_json_bytes(body, "provider request body")
    return copy.deepcopy(request)


def build_request_from_env(
    config: dict[str, Any],
    envelope: dict[str, Any],
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    credential = resolve_credential(config, environ)
    return build_request(config, envelope, credential=credential)


def parse_response(provider: str, response: Any) -> dict[str, Any]:
    """Normalize a provider response for a registered provider; performs no I/O."""
    if type(provider) is not str or provider not in _ADAPTERS:
        _fail("provider", f"unknown provider {provider!r}", unsupported=True)
    return _ADAPTERS[provider].parse_response(response)


def adapter_summary() -> dict[str, Any]:
    return {
        "request_format": PROVIDER_REQUEST_FORMAT,
        "response_format": PROVIDER_RESPONSE_FORMAT,
        "builtin_providers": sorted(_BUILTIN_ADAPTERS),
        "providers": list_providers(),
        "transports": {"claude-code": "cli", "gemini": "http", "openai-codex": "http", "local": "http"},
        "limits": {
            "max_response_bytes": MAX_RESPONSE_BYTES,
            "max_output_tokens": 1_000_000,
        },
        "non_claims": [
            "adapters do not perform network requests or execute commands",
            "secrets are passed in memory or resolved from api_key_env; config rejects secret-like keys",
            "normalization is shape compatibility, not semantic equivalence across providers",
        ],
    }
