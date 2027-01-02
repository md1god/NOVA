import unittest
from nova.agents.providers import register_adapter, validate_provider_config, resolve_credential, _ADAPTERS, _BUILTIN_ADAPTERS
from nova.errors import NovaError

class _Dummy:
    def build_request(self, config, prompt, envelope_digest, credential): return {}
    def parse_response(self, response): return {}

class ProviderFailClosedTests(unittest.TestCase):
    def tearDown(self):
        # clean up custom adapter
        _ADAPTERS.pop('myprov', None)

    def test_custom_provider_without_allowlist_cannot_read_env(self):
        register_adapter('myprov', _Dummy())
        cfg = {'provider':'myprov','model':'m1','api_key_env':'ANY_KEY'}
        with self.assertRaises(NovaError):
            validate_provider_config(cfg)
        with self.assertRaises(NovaError):
            resolve_credential(cfg, {'ANY_KEY':'secret'})

    def test_builtin_provider_still_allows_exact_name(self):
        cfg = {'provider':'openai-codex','model':'gpt-4','api_key_env':'OPENAI_API_KEY'}
        validate_provider_config(cfg)

if __name__ == '__main__':
    unittest.main()
