"""Regression tests for fail-closed service-provider registration."""
import unittest

from nova.core import Capability, NovaError
from nova.errors import ErrorCode
from nova.services import run_with_providers
from nova.text import parse_text


TRACE = """
graph main {
  capability t: Trace.Write
  input x: i32
  y: i32 = core.i32.trace(value: x) using t
  out y = y
}
"""


class ProviderWithoutConfig:
    name = "missing-config"
    version = 1
    authority = "Trace.Write"

    def __init__(self):
        self.opened = False
        self.closed = False

    def open(self):
        self.opened = True
        return Capability(self.authority, lambda value: value)

    def close(self):
        self.closed = True


class ProviderWithInvalidConfig(ProviderWithoutConfig):
    name = "invalid-config"

    def config(self):
        return ["not", "a", "mapping"]


class ServiceEffectPreflightTests(unittest.TestCase):
    def test_provider_metadata_is_validated_before_open_or_execution(self):
        module = parse_text(TRACE)
        for provider in (ProviderWithoutConfig(), ProviderWithInvalidConfig()):
            with self.subTest(provider=provider.name):
                executed = []

                def execute(*_args):
                    executed.append(True)
                    return {"y": 1}

                with self.assertRaises(NovaError) as ctx:
                    run_with_providers(module, {"t": provider}, {"x": 1}, execute=execute)

                self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
                self.assertFalse(provider.opened)
                self.assertFalse(provider.closed)
                self.assertEqual(executed, [])

    def test_non_mapping_provider_collection_is_a_structured_error(self):
        with self.assertRaises(NovaError) as ctx:
            run_with_providers(parse_text(TRACE), [], {"x": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_provider_configuration_is_snapshotted_before_open(self):
        class OrderedProvider:
            name = "ordered"
            version = 1
            authority = "Trace.Write"

            def __init__(self):
                self.configured = False

            def config(self):
                self.configured = True
                return {"mode": "deterministic"}

            def open(self):
                if not self.configured:
                    raise AssertionError("provider opened before metadata preflight")
                return Capability(self.authority, lambda value: value)

            def close(self):
                pass

        provider = OrderedProvider()
        result = run_with_providers(parse_text(TRACE), {"t": provider}, {"x": 3})
        self.assertEqual(result["outputs"], {"y": 3})
        self.assertEqual(result["providers"][0]["provider"], "ordered")
        self.assertEqual(len(result["providers"][0]["config_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
