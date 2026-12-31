import json
import unittest

from nova.agent_protocol import validate_envelope
from nova.agents.providers import (
    DEFAULT_CLAUDE_COMMAND,
    DEFAULT_GEMINI_URL,
    DEFAULT_OPENAI_URL,
    PROVIDER_REQUEST_FORMAT,
    PROVIDER_RESPONSE_FORMAT,
    adapter_summary,
    build_request,
    build_request_from_env,
    list_providers,
    parse_response,
    register_adapter,
    resolve_credential,
    unregister_adapter,
    validate_endpoint,
    validate_provider_config,
)
from nova.errors import ErrorCode, NovaError


def make_envelope(message_id="msg-1", kind="proposal", payload=None):
    envelope = {
        "format": "nova.agent-envelope/0.1",
        "protocol_version": "0.1",
        "message_id": message_id,
        "sender": "agent:planner",
        "recipient": "agent:implementer",
        "kind": kind,
        "payload": payload if payload is not None else {"goal": "add adapter tests"},
        "capability_requirements": [],
    }
    return validate_envelope(envelope)


class ProviderConfigTests(unittest.TestCase):
    def test_summary_lists_builtin_providers_and_non_claims(self):
        summary = adapter_summary()
        self.assertEqual(summary["request_format"], PROVIDER_REQUEST_FORMAT)
        self.assertEqual(summary["response_format"], PROVIDER_RESPONSE_FORMAT)
        self.assertEqual(summary["builtin_providers"], ["claude-code", "gemini", "local", "openai-codex"])
        self.assertEqual(summary["transports"]["claude-code"], "cli")
        self.assertEqual(summary["transports"]["gemini"], "http")
        self.assertTrue(any("do not perform network" in item for item in summary["non_claims"]))
        self.assertEqual(list_providers(), ["claude-code", "gemini", "local", "openai-codex"])

    def test_closed_config_validation(self):
        valid = [
            {"provider": "claude-code", "model": "claude-sonnet-4"},
            {"provider": "gemini", "model": "gemini-2.5-flash", "max_output_tokens": 1024, "temperature": 0.2},
            {"provider": "openai-codex", "model": "gpt-5", "endpoint": "https://example.test/v1/chat"},
            {"provider": "local", "model": "qwen", "endpoint": "http://127.0.0.1:11434/v1/chat/completions"},
        ]
        for config in valid:
            self.assertEqual(validate_provider_config(config), config)
        with self.assertRaises(NovaError):
            validate_provider_config([])
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "unknown"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "extra": 1})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "bad model"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "max_output_tokens": 0})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "max_output_tokens": True})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "temperature": 3})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "temperature": float("nan")})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "api_key_env": "lowercase"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "local", "model": "m"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "claude-code", "endpoint": "https://example.test"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "claude-code", "api_key_env": "CLAUDE_KEY"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "command": "claude"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider": "gemini", "model": "m", "endpoint": "ftp://host/x"})

    def test_inline_secret_keys_are_rejected_everywhere(self):
        for key in ("api_key", "apiKey", "token", "secret", "password", "authorization", "credential"):
            with self.assertRaises(NovaError) as ctx:
                validate_provider_config({"provider": "gemini", "model": "m", key: "do-not-store"})
            self.assertNotIn("do-not-store", str(ctx.exception))
        nested = {"provider": "gemini", "model": "m", "endpoint": "https://example.test/x"}
        nested["x"] = {"Token": "secret-value"}
        # Unknown field check fires, but nested secret detection must never echo the value.
        with self.assertRaises(NovaError) as ctx:
            validate_provider_config(nested)
        self.assertNotIn("secret-value", str(ctx.exception))
        with self.assertRaises(NovaError) as ctx:
            validate_provider_config({"provider": "gemini", "model": "m", "apiKey": "value-123"})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertNotIn("value-123", str(ctx.exception))

    def test_endpoint_validation_rejects_embedded_credentials_and_control_chars(self):
        self.assertEqual(validate_endpoint("http://127.0.0.1:8080/v1"), "http://127.0.0.1:8080/v1")
        self.assertEqual(validate_endpoint("https://example.test/a/b?x=1"), "https://example.test/a/b?x=1")
        for bad in (
            "http://user:pass@example.test/v1",
            "http://example.test/v1#frag",
            "https://example.test/with space",
            "ftp://example.test/x",
            "not-a-url",
            "",
            None,
        ):
            with self.assertRaises(NovaError):
                validate_endpoint(bad)

    def test_credential_resolution_from_env_name(self):
        config = {"provider": "gemini", "model": "gemini-x", "api_key_env": "NOVA_TEST_KEY"}
        self.assertEqual(resolve_credential(config, {"NOVA_TEST_KEY": "abc"}), "abc")
        self.assertIsNone(resolve_credential(config, {}))
        self.assertIsNone(resolve_credential({"provider": "gemini", "model": "m"}, {"X": "y"}))
        with self.assertRaises(NovaError):
            resolve_credential(config, {"NOVA_TEST_KEY": ""})
        with self.assertRaises(NovaError):
            resolve_credential(config, {"NOVA_TEST_KEY": "bad\nvalue"})
        with self.assertRaises(NovaError):
            resolve_credential(config, {"NOVA_TEST_KEY": "x" * 5000})


class BuildRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.envelope = make_envelope()

    def test_claude_code_cli_request(self):
        config = {"provider": "claude-code", "model": "claude-sonnet-4", "max_output_tokens": 500}
        request = build_request(config, self.envelope)
        self.assertEqual(request["format"], PROVIDER_REQUEST_FORMAT)
        self.assertEqual(request["provider"], "claude-code")
        self.assertEqual(request["transport"], "cli")
        self.assertIsNone(request["url"])
        self.assertEqual(request["headers"], {})
        argv = request["argv"]
        self.assertEqual(argv[0], DEFAULT_CLAUDE_COMMAND)
        self.assertEqual(argv[1], "-p")
        self.assertEqual(json.loads(argv[2]), self.envelope)
        self.assertEqual(argv[3:], ["--output-format", "json", "--model", "claude-sonnet-4"])
        custom = build_request({"provider": "claude-code", "command": "claude-local"}, self.envelope)
        self.assertEqual(custom["argv"][0], "claude-local")
        with self.assertRaises(NovaError):
            build_request(config, self.envelope, credential="not-allowed")

    def test_gemini_request_shape_and_default_url(self):
        config = {
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "max_output_tokens": 256,
            "temperature": 0.5,
        }
        request = build_request(config, self.envelope, credential="gem-key")
        self.assertEqual(request["transport"], "http")
        self.assertEqual(
            request["url"],
            DEFAULT_GEMINI_URL.replace("{model}", "gemini-2.5-flash"),
        )
        self.assertEqual(request["headers"]["content-type"], "application/json")
        self.assertEqual(request["headers"]["x-goog-api-key"], "gem-key")
        body = request["body"]
        self.assertEqual(body["contents"][0]["role"], "user")
        self.assertIn("parts", body["contents"][0])
        self.assertEqual(json.loads(body["contents"][0]["parts"][0]["text"]), self.envelope)
        self.assertEqual(body["generationConfig"], {"maxOutputTokens": 256, "temperature": 0.5})
        no_temp = build_request({"provider": "gemini", "model": "gemini-x"}, self.envelope)
        self.assertNotIn("generationConfig", no_temp["body"])
        self.assertNotIn("x-goog-api-key", no_temp["headers"])
        custom = build_request(
            {"provider": "gemini", "model": "gemini-x", "endpoint": "https://example.test/{model}:run"},
            self.envelope,
        )
        self.assertEqual(custom["url"], "https://example.test/gemini-x:run")
        with self.assertRaises(NovaError):
            build_request({"provider": "gemini"}, self.envelope)

    def test_openai_codex_request_shape_and_auth(self):
        config = {
            "provider": "openai-codex",
            "model": "gpt-5",
            "max_output_tokens": 512,
            "temperature": 0,
        }
        request = build_request(config, self.envelope, credential="oa-key")
        self.assertEqual(request["url"], DEFAULT_OPENAI_URL)
        self.assertEqual(request["headers"]["authorization"], "Bearer oa-key")
        self.assertEqual(request["headers"]["content-type"], "application/json")
        body = request["body"]
        self.assertEqual(body["model"], "gpt-5")
        self.assertEqual(body["max_tokens"], 512)
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(json.loads(body["messages"][0]["content"]), self.envelope)
        plain = build_request({"provider": "openai-codex", "model": "gpt-5"}, self.envelope)
        self.assertNotIn("authorization", plain["headers"])
        self.assertNotIn("max_tokens", plain["body"])
        with self.assertRaises(NovaError):
            build_request({"provider": "openai-codex"}, self.envelope)

    def test_local_openai_compatible_request_requires_explicit_endpoint(self):
        config = {
            "provider": "local",
            "model": "qwen2.5",
            "endpoint": "http://127.0.0.1:11434/v1/chat/completions",
        }
        request = build_request(config, self.envelope)
        self.assertEqual(request["provider"], "local")
        self.assertEqual(request["url"], config["endpoint"])
        self.assertEqual(request["body"]["model"], "qwen2.5")
        self.assertEqual(request["body"]["messages"][0]["role"], "user")
        self.assertNotIn("authorization", request["headers"])
        with self.assertRaises(NovaError):
            build_request({"provider": "local", "model": "qwen2.5"}, self.envelope)

    def test_build_request_validates_envelope_and_credential_and_does_not_mutate_input(self):
        config = {"provider": "openai-codex", "model": "gpt-5"}
        envelope = make_envelope()
        original = json.loads(json.dumps(envelope))
        request = build_request(config, envelope)
        request["body"]["model"] = "mutated"
        self.assertEqual(envelope, original)
        fresh = build_request(config, envelope)
        self.assertEqual(fresh["body"]["model"], "gpt-5")
        with self.assertRaises(NovaError):
            build_request(config, {"format": "wrong"})
        with self.assertRaises(NovaError):
            build_request(config, envelope, credential="")
        with self.assertRaises(NovaError):
            build_request(config, envelope, credential="bad\nvalue")
        with self.assertRaises(NovaError):
            build_request(config, envelope, credential="x" * 5000)

    def test_build_request_from_env_helper(self):
        config = {"provider": "gemini", "model": "gemini-x", "api_key_env": "NOVA_PROVIDER_TEST_KEY"}
        request = build_request_from_env(config, self.envelope, {"NOVA_PROVIDER_TEST_KEY": "env-key"})
        self.assertEqual(request["headers"]["x-goog-api-key"], "env-key")
        no_key = build_request_from_env(config, self.envelope, {})
        self.assertNotIn("x-goog-api-key", no_key["headers"])


class ParseResponseTests(unittest.TestCase):
    def test_claude_code_response_normalization(self):
        fixture = {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": "done",
            "usage": {"input_tokens": 12, "output_tokens": 34},
            "model": "claude-sonnet-4",
        }
        for payload in (fixture, json.dumps(fixture).encode("utf-8"), json.dumps(fixture)):
            result = parse_response("claude-code", payload)
            self.assertEqual(result["format"], PROVIDER_RESPONSE_FORMAT)
            self.assertEqual(result["provider"], "claude-code")
            self.assertEqual(result["text"], "done")
            self.assertEqual(result["finish_reason"], "success")
            self.assertEqual(result["model"], "claude-sonnet-4")
            self.assertEqual(result["usage"], {"input_tokens": 12, "output_tokens": 34})
            self.assertEqual(result["tool_calls"], [])
        error_fixture = dict(fixture, is_error=True)
        with self.assertRaises(NovaError) as ctx:
            parse_response("claude-code", error_fixture)
        self.assertEqual(ctx.exception.category, "execution")
        with self.assertRaises(NovaError):
            parse_response("claude-code", {"is_error": False})
        with self.assertRaises(NovaError):
            parse_response("claude-code", {"result": 4})
        with self.assertRaises(NovaError):
            parse_response("claude-code", {"result": "ok", "usage": []})

    def test_gemini_response_normalization_with_text_and_function_call(self):
        fixture = {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {"text": "hello "},
                            {"text": "world"},
                            {"functionCall": {"name": "lookup", "args": {"q": "x"}}},
                        ],
                    },
                    "finishReason": "STOP",
                }
            ],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 7},
            "modelVersion": "gemini-2.5-flash",
        }
        result = parse_response("gemini", json.dumps(fixture).encode())
        self.assertEqual(result["text"], "hello world")
        self.assertEqual(result["finish_reason"], "STOP")
        self.assertEqual(result["model"], "gemini-2.5-flash")
        self.assertEqual(result["usage"], {"input_tokens": 5, "output_tokens": 7})
        self.assertEqual(
            result["tool_calls"],
            [{"id": None, "name": "lookup", "arguments": {"q": "x"}}],
        )
        for bad in (
            {},
            {"candidates": []},
            {"candidates": [{"content": {"parts": "x"}}]},
            {"candidates": [{"content": {"parts": [{"text": 3}]}}]},
            {"candidates": [{"content": {"parts": [{"functionCall": {"name": "x", "args": []}}]}}]},
            {"candidates": [{"content": {"parts": []}}], "usageMetadata": []},
        ):
            with self.assertRaises(NovaError):
                parse_response("gemini", bad)

    def test_openai_response_normalization_with_tool_calls(self):
        fixture = {
            "model": "gpt-5",
            "choices": [
                {
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": "thinking",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "search", "arguments": '{"q": "nova"}'},
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 9, "completion_tokens": 3},
        }
        result = parse_response("openai-codex", fixture)
        self.assertEqual(result["provider"], "openai-codex")
        self.assertEqual(result["text"], "thinking")
        self.assertEqual(result["finish_reason"], "tool_calls")
        self.assertEqual(result["usage"], {"input_tokens": 9, "output_tokens": 3})
        self.assertEqual(
            result["tool_calls"],
            [{"id": "call_1", "name": "search", "arguments": {"q": "nova"}}],
        )
        local_result = parse_response("local", fixture)
        self.assertEqual(local_result["provider"], "local")
        self.assertEqual(local_result["tool_calls"], result["tool_calls"])
        for bad in (
            {},
            {"choices": []},
            {"choices": [{"message": {"content": 4}}]},
            {"choices": [{"message": {"content": "x", "tool_calls": {}}}]},
            {"choices": [{"message": {"content": "x", "tool_calls": [{"id": "c", "type": "other", "function": {"name": "f"}}]}}]},
            {"choices": [{"message": {"content": "x", "tool_calls": [{"id": "c", "function": {"name": "f", "arguments": "{bad"}}]}}]},
            {"choices": [{"message": {"content": "x", "tool_calls": [{"id": "c", "function": {"name": "f", "arguments": "[]"}}]}}]},
            {"choices": [{"message": {"content": "x"}}], "usage": []},
        ):
            with self.assertRaises(NovaError):
                parse_response("openai-codex", bad)

    def test_parse_response_rejects_bad_transport_envelopes(self):
        for bad in (None, [], 4, b"{not json", b"\xff\xfe", "NaN", '{"x": NaN}'):
            with self.assertRaises(NovaError):
                parse_response("openai-codex", bad)
        oversized = b'{"x":"' + b"a" * (4 * 1024 * 1024) + b'"}'
        with self.assertRaises(NovaError):
            parse_response("gemini", oversized)
        with self.assertRaises(NovaError) as ctx:
            parse_response("missing-provider", {})
        self.assertEqual(ctx.exception.code, ErrorCode.UNSUPPORTED_BACKEND)


class CustomAdapterTests(unittest.TestCase):
    def test_custom_adapter_registration_and_dispatch(self):
        class EchoAdapter:
            name = "echo-test"

            def build_request(self, config, prompt, envelope_digest, credential):
                return {
                    "format": PROVIDER_REQUEST_FORMAT,
                    "provider": "echo-test",
                    "transport": "none",
                    "url": None,
                    "argv": None,
                    "headers": {},
                    "body": {"echo": prompt, "digest": envelope_digest},
                }

            def parse_response(self, response):
                return {"format": PROVIDER_RESPONSE_FORMAT, "provider": "echo-test", "text": str(response)}

        register_adapter("echo-test", EchoAdapter())
        try:
            self.assertIn("echo-test", list_providers())
            config = validate_provider_config({"provider": "echo-test", "model": "echo-1"})
            self.assertEqual(config["provider"], "echo-test")
            envelope = make_envelope(message_id="echo-msg")
            request = build_request({"provider": "echo-test", "model": "echo-1"}, envelope)
            self.assertEqual(request["provider"], "echo-test")
            self.assertEqual(json.loads(request["body"]["echo"]), envelope)
            self.assertEqual(request["body"]["digest"], "echo-msg")
            self.assertEqual(parse_response("echo-test", "x")["text"], "x")
            with self.assertRaises(NovaError):
                register_adapter("echo-test", EchoAdapter())
            with self.assertRaises(NovaError):
                register_adapter("echo-test", object(), replace=True)
            register_adapter("echo-test", EchoAdapter(), replace=True)
            self.assertEqual(list_providers().count("echo-test"), 1)
        finally:
            unregister_adapter("echo-test")
        self.assertNotIn("echo-test", list_providers())
        with self.assertRaises(NovaError):
            unregister_adapter("openai-codex")
        with self.assertRaises(NovaError):
            register_adapter("bad name", EchoAdapter())
        with self.assertRaises(NovaError):
            register_adapter("echo-test", object())
        with self.assertRaises(NovaError):
            unregister_adapter("echo-test")


if __name__ == "__main__":
    unittest.main()
