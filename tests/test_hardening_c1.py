import io, json, tempfile, unittest, zipfile
from pathlib import Path

from nova.agents.governance import _is_protected_path, _entry_is_protected
from nova.errors import NovaError
from nova.packages import LocalRegistry
from nova.ffi.python import NovaPythonBridge


class GovernanceCaseTests(unittest.TestCase):
    def test_protected_path_check_ignores_case(self):
        self.assertTrue(_is_protected_path("Spec/foo.txt"))
        self.assertTrue(_is_protected_path("SPEC/foo.txt"))
        self.assertTrue(_is_protected_path(".GitHub/workflows/x.yml"))
        self.assertTrue(_is_protected_path("docs/SPEC/x.md"))
        self.assertTrue(_entry_is_protected("Spec/foo.txt"))
        self.assertFalse(_is_protected_path("src/spec_notes.txt"))

class PackagesTests(unittest.TestCase):
    def test_non_object_payload_raises_novaerror(self):
        with tempfile.TemporaryDirectory() as d:
            r = LocalRegistry(d)
            payload = b'["not","an","object"]'
            digest = r.cache.put(payload)
            meta = r._meta_path('pkg','1.0.0')
            meta.parent.mkdir(parents=True, exist_ok=True)
            meta.write_text(json.dumps({'digest':digest,'name':'pkg','version':'1.0.0'}))
            with self.assertRaises(NovaError):
                r.resolve('pkg','1.0.0')

    def test_non_object_metadata_raises_novaerror(self):
        with tempfile.TemporaryDirectory() as d:
            r = LocalRegistry(d)
            meta = r._meta_path('pkg','1.0.0')
            meta.parent.mkdir(parents=True, exist_ok=True)
            meta.write_text('[]')
            with self.assertRaises(NovaError):
                r.resolve('pkg','1.0.0')

class FfiPythonTests(unittest.TestCase):
    def test_bridge_copies_module_after_validation(self):
        module = {
            "format":"nova.graph/0.1","module":"m",
            "graphs":[{"name":"main","nodes":[{"id":"a","op":"core.const","inputs":{},"outputs":{"value":"i32"},"attributes":{"value":1},"version":1}],
            "outputs":{"r":"a.value"}}]
        }
        b = NovaPythonBridge(module)
        module["graphs"][0]["nodes"][0]["attributes"]["value"] = "BAD"
        out = b.call("main")
        self.assertEqual(out["r"], 1)

if __name__ == '__main__':
    unittest.main()

from nova.agents.providers import validate_provider_config, validate_endpoint

class ProviderHardeningTests(unittest.TestCase):
    def test_api_key_env_exact_names_only(self):
        # wrong / prefixed names rejected
        for env in ["AWS_SECRET_ACCESS_KEY", "GEMINI_API_KEYX", "GEMINI_FOO", "GOOGLE_FOO", "OPENAI_FOO", "OLLAMA_API_KEY", "LM_API_KEY"]:
            with self.assertRaises(NovaError):
                validate_provider_config({"provider":"gemini","model":"gemini-1.5-pro","api_key_env":env})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"openai-codex","model":"gpt-4","api_key_env":"GEMINI_API_KEY"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"local","model":"m","endpoint":"http://localhost:8080","api_key_env":"AWS_SECRET_ACCESS_KEY"})
        # exact names allowed
        validate_provider_config({"provider":"gemini","model":"gemini-1.5-pro","api_key_env":"GEMINI_API_KEY"})
        validate_provider_config({"provider":"gemini","model":"gemini-1.5-pro","api_key_env":"GOOGLE_API_KEY"})
        validate_provider_config({"provider":"openai-codex","model":"gpt-4","api_key_env":"OPENAI_API_KEY"})
        validate_provider_config({"provider":"local","model":"m","endpoint":"http://localhost:8080","api_key_env":"LOCAL_API_KEY"})
        validate_provider_config({"provider":"local","model":"m","endpoint":"http://localhost:8080","api_key_env":"OPENAI_API_KEY"})

    def test_endpoint_requires_https_except_localhost_and_valid_port(self):
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"openai-codex","model":"gpt-4","endpoint":"http://evil.example.com/v1"})
        with self.assertRaises(NovaError):
            validate_endpoint("http://evil.example.com/v1")
        # invalid ports
        with self.assertRaises(NovaError):
            validate_endpoint("https://api.openai.com:99999/v1")
        with self.assertRaises(NovaError):
            validate_endpoint("https://api.openai.com:0/v1")
        with self.assertRaises(NovaError):
            validate_endpoint("https://api.openai.com:-1/v1")
        with self.assertRaises(NovaError):
            validate_endpoint("https://api.openai.com:abc/v1")
        # localhost http allowed
        validate_endpoint("http://localhost:8080/v1")
        validate_endpoint("http://127.0.0.1:8080/v1")
        validate_endpoint("http://[::1]:8080/v1")
        # https allowed
        validate_endpoint("https://api.openai.com/v1/chat/completions")

    def test_model_rejects_slash_and_dotdot(self):
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"openai-codex","model":"foo/bar"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"openai-codex","model":"a..b"})
        with self.assertRaises(NovaError):
            validate_provider_config({"provider":"gemini","model":"../evil"})
        validate_provider_config({"provider":"openai-codex","model":"gpt-4.1-mini"})
        validate_provider_config({"provider":"gemini","model":"gemini-1.5-pro"})
