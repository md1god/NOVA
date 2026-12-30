import unittest

from nova import services
from nova.core import NovaError, execute_module
from nova.errors import ErrorCode
from nova.pybackend import execute_module_compiled
from nova.services import FixtureFiles, RecordingTrace, needs, run_with_providers
from nova.text import parse_text

TRACE = """
graph main {
  capability t: Trace.Write
  input x: i32
  y: i32 = core.i32.trace(value: x) using t
  out y = y
}
"""
FILES = """
graph main {
  capability f: File.Read
  input path: str
  max: i32 = const 16
  data: bytes = core.file.read.bytes(path: path, max_bytes: max) using f
  out data = data
}
"""
PURE = """
graph main {
  input x: i32
  out x = x
}
"""


class ServiceProviderTest(unittest.TestCase):
    def test_needs_lists_declared_capabilities(self):
        self.assertEqual(needs(parse_text(TRACE)), {"t": "Trace.Write"})
        self.assertEqual(needs(parse_text(PURE)), {})

    def test_trace_provider_records_values_and_provider_identity(self):
        provider = RecordingTrace()
        run = run_with_providers(parse_text(TRACE), {"t": provider}, {"x": 7})
        self.assertEqual(run["outputs"], {"y": 7})
        self.assertEqual(provider.values, [7])
        self.assertEqual(run["providers"][0]["provider"], "recording-trace")
        self.assertEqual(run["providers"][0]["authority"], "Trace.Write")

    def test_same_fixture_gives_same_output_and_same_provider_digest(self):
        fixture = {"hello.txt": b"hello"}
        first = run_with_providers(parse_text(FILES), {"f": FixtureFiles(fixture)}, {"path": "hello.txt"})
        second = run_with_providers(parse_text(FILES), {"f": FixtureFiles(dict(fixture))}, {"path": "hello.txt"})
        self.assertEqual(first["outputs"], {"data": [104, 101, 108, 108, 111]})
        self.assertEqual(first, second)

    def test_different_fixture_content_changes_the_digest(self):
        a = run_with_providers(parse_text(FILES), {"f": FixtureFiles({"a.txt": b"one"})}, {"path": "a.txt"})
        b = run_with_providers(parse_text(FILES), {"f": FixtureFiles({"a.txt": b"two"})}, {"path": "a.txt"})
        self.assertNotEqual(a["providers_sha256"], b["providers_sha256"])
        self.assertNotEqual(a["outputs"], b["outputs"])

    def test_missing_provider_runs_nothing(self):
        with self.assertRaises(NovaError) as ctx:
            run_with_providers(parse_text(TRACE), {}, {"x": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_wrong_authority_is_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            run_with_providers(parse_text(TRACE), {"t": FixtureFiles({})}, {"x": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_unneeded_provider_is_rejected(self):
        with self.assertRaises(NovaError) as ctx:
            run_with_providers(parse_text(PURE), {"t": RecordingTrace()}, {"x": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_invalid_fixture_values_raise_structured_errors(self):
        with self.assertRaises(NovaError) as ctx:
            FixtureFiles({"bad.bin": 1})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        with self.assertRaises(NovaError) as ctx:
            FixtureFiles({"bad\0name": b"x"})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_fixture_paths_are_canonical_and_cannot_alias(self):
        invalid_paths = ("a/", "a//b", "a/./b", "a\\\\b", "C:/secret", "C:secret")
        for path in invalid_paths:
            with self.subTest(path=path):
                with self.assertRaises(NovaError) as ctx:
                    FixtureFiles({path: b"x"})
                self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

        # A file cannot also be a parent directory for another fixture file.
        with self.assertRaises(NovaError) as ctx:
            FixtureFiles({"a": b"file", "a/b": b"child"})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

        # Different spellings of the same filesystem path must not produce
        # different outputs under the same sorted provider configuration.
        with self.assertRaises(NovaError):
            FixtureFiles({"a": b"first", "a/": b"second"})
        with self.assertRaises(NovaError):
            FixtureFiles({"dir/file": b"first", "dir//file": b"second"})

    def test_fixture_rejects_unpaired_surrogate_paths_as_invalid_utf8(self):
        with self.assertRaises(NovaError) as ctx:
            FixtureFiles({"bad" + chr(0xD800): b"x"})
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_fixture_cannot_escape_and_missing_file_is_an_error(self):
        for bad in ("../x", "/etc/passwd"):
            with self.assertRaises(NovaError):
                FixtureFiles({bad: b"x"})
        with self.assertRaises(NovaError):
            FixtureFiles({"a": "text, not bytes"})
        with self.assertRaises(NovaError):
            run_with_providers(parse_text(FILES), {"f": FixtureFiles({"a.txt": b"x"})}, {"path": "nope.txt"})
        with self.assertRaises(NovaError):  # reading outside the fixture root stays blocked
            run_with_providers(parse_text(FILES), {"f": FixtureFiles({"a.txt": b"x"})}, {"path": "../a.txt"})

    def test_fixture_directory_is_removed_after_the_run(self):
        provider = FixtureFiles({"a.txt": b"x"})
        run_with_providers(parse_text(FILES), {"f": provider}, {"path": "a.txt"})
        self.assertIsNone(provider._dir)

    def test_works_with_the_compiled_python_backend_too(self):
        module = parse_text(TRACE)
        reference = run_with_providers(module, {"t": RecordingTrace()}, {"x": 5})
        compiled = run_with_providers(module, {"t": RecordingTrace()}, {"x": 5}, execute=execute_module_compiled)
        self.assertEqual(reference, compiled)

    def test_a_provider_does_not_widen_what_the_validator_allows(self):
        undeclared = parse_text(TRACE.replace("  capability t: Trace.Write\n", ""))
        with self.assertRaises(NovaError):
            run_with_providers(undeclared, {}, {"x": 1})


if __name__ == "__main__":
    unittest.main()
