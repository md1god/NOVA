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

DOUBLE_TRACE = """
graph main {
  capability first: Trace.Write
  capability second: Trace.Write
  input x: i32
  a: i32 = core.i32.trace(value: x) using first
  b: i32 = core.i32.trace(value: a) using second
  out b = b
}
"""


class ClosingHandler:
    def __init__(self, label, events, fail=False):
        self.label = label
        self.events = events
        self.fail = fail

    def __call__(self, value):
        return value

    def close(self):
        self.events.append(f"grant:{self.label}")
        if self.fail:
            raise RuntimeError(f"grant close failed: {self.label}")


class ClosingProvider:
    version = 1
    authority = "Trace.Write"

    def __init__(self, label, events, *, fail_grant_close=False, wrong_authority=False):
        self.name = label
        self.events = events
        self.fail_grant_close = fail_grant_close
        self.wrong_authority = wrong_authority

    def config(self):
        return {"label": self.name}

    def open(self):
        authority = "Other.Authority" if self.wrong_authority else self.authority
        return Capability(authority, ClosingHandler(self.name, self.events, self.fail_grant_close))

    def close(self):
        self.events.append(f"provider:{self.name}")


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


    def test_opened_grants_must_match_the_declared_authority_before_execution(self):
        events = []
        provider = ClosingProvider("bad-grant", events, wrong_authority=True)
        executed = []

        with self.assertRaises(NovaError) as ctx:
            run_with_providers(
                parse_text(TRACE),
                {"t": provider},
                {"x": 1},
                execute=lambda *_args: executed.append(True) or {"y": 1},
            )

        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        self.assertEqual(executed, [])
        self.assertEqual(events, ["grant:bad-grant", "provider:bad-grant"])

    def test_all_grants_and_providers_are_closed_when_one_grant_close_fails(self):
        events = []
        providers = {
            "first": ClosingProvider("first", events, fail_grant_close=True),
            "second": ClosingProvider("second", events),
        }

        with self.assertRaisesRegex(RuntimeError, "grant close failed: first"):
            run_with_providers(parse_text(DOUBLE_TRACE), providers, {"x": 2})

        self.assertEqual(
            events,
            ["grant:first", "grant:second", "provider:first", "provider:second"],
        )

    def test_cleanup_failure_does_not_mask_execution_failure(self):
        events = []
        provider = ClosingProvider("cleanup-error", events, fail_grant_close=True)

        def fail_execution(*_args):
            raise ValueError("execution failed")

        with self.assertRaisesRegex(ValueError, "execution failed"):
            run_with_providers(parse_text(TRACE), {"t": provider}, {"x": 1}, execute=fail_execution)

        self.assertEqual(events, ["grant:cleanup-error", "provider:cleanup-error"])

    def test_provider_lifecycle_callables_are_snapshotted_before_config_runs(self):
        events = []

        class MutatingProvider:
            name = "mutating"
            version = 1
            authority = "Trace.Write"

            def config(self):
                events.append("config")
                self.open = lambda: events.append("replacement-open") or Capability(
                    self.authority, lambda value: value
                )
                self.close = lambda: events.append("replacement-close")
                return {"mode": "deterministic"}

            def open(self):
                events.append("original-open")
                return Capability(self.authority, lambda value: value)

            def close(self):
                events.append("original-close")

        result = run_with_providers(parse_text(TRACE), {"t": MutatingProvider()}, {"x": 4})
        self.assertEqual(result["outputs"], {"y": 4})
        self.assertEqual(events, ["config", "original-open", "original-close"])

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
