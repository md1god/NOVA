import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from nova.core import Capability, NovaError, execute_module, validate_module
from nova.errors import ErrorCode
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


FILE_READ = """
graph g {
  capability f: File.Read
  input path: str
  max: i32 = const 16
  data: bytes = core.file.read.bytes(path: path, max_bytes: max) using f
  out data = data
}
"""


class FileReadEffectTests(unittest.TestCase):
    def test_file_read_requires_explicit_grant(self):
        module = parse_text(FILE_READ)
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, inputs={"path": "hello.txt"})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_file_read_success_with_scoped_grant(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            result = execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
            self.assertEqual(result, {"data": [104, 101, 108, 108, 111]})

    def test_file_read_rejects_empty_and_nul_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.txt").write_bytes(b"abc")
            grant = Capability("File.Read", scope=str(root))
            module = parse_text(FILE_READ)
            with self.assertRaises(NovaError) as empty:
                execute_module(module, None, {"f": grant}, {"path": ""})
            self.assertEqual(empty.exception.code, ErrorCode.INVALID_INPUT)
            with self.assertRaises(NovaError) as nul:
                execute_module(module, None, {"f": grant}, {"path": "a\x00b.txt"})
            self.assertEqual(nul.exception.code, ErrorCode.INVALID_INPUT)

    def test_file_read_rejects_bool_and_oversized_max_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.txt").write_bytes(b"abc")
            from nova.files import read_file_bytes
            # bool is rejected (must be i32, not bool) even though bool subclasses int
            with self.assertRaises(NovaError) as bad_bool:
                read_file_bytes(str(root), "a.txt", True, "test", max_array_length=16)
            self.assertEqual(bad_bool.exception.code, ErrorCode.INVALID_INPUT)
            # max_bytes above runtime max_array_length fails closed
            with self.assertRaises(NovaError) as too_big:
                read_file_bytes(str(root), "a.txt", 17, "test", max_array_length=16)
            self.assertEqual(too_big.exception.code, ErrorCode.LIMIT_EXCEEDED)

    def test_file_read_rejects_scope_root_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink not supported")
            (real / "a.txt").write_bytes(b"abc")
            grant = Capability("File.Read", scope=str(link))
            module = parse_text(FILE_READ)
            with self.assertRaises(NovaError) as err:
                execute_module(module, None, {"f": grant}, {"path": "a.txt"})
            self.assertEqual(err.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_symlinked_scope_ancestor(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            real_parent = base / "real"
            scope_child = real_parent / "scope"
            scope_child.mkdir(parents=True)
            (scope_child / "a.txt").write_bytes(b"secret")
            alias_parent = base / "alias"
            try:
                alias_parent.symlink_to(real_parent, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink not supported")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(alias_parent / "scope"))
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "a.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_hardlinked_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scope"
            root.mkdir()
            original = Path(td) / "original.txt"
            original.write_bytes(b"secret")
            linked = root / "linked.txt"
            try:
                os.link(original, linked)
            except OSError:
                self.skipTest("hard links are unavailable")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            with self.assertRaisesRegex(NovaError, "single-link regular file"):
                execute_module(module, None, {"f": grant}, {"path": "linked.txt"})

    def test_file_read_rejects_path_traversal_and_absolute(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            for bad in ("../hello.txt", "/etc/passwd", "sub/../../hello.txt"):
                with self.subTest(bad=bad):
                    with self.assertRaises(NovaError) as ctx:
                        execute_module(module, None, {"f": grant}, {"path": bad})
                    self.assertIn(ctx.exception.code, (ErrorCode.CAPABILITY_AUTHORITY, ErrorCode.INVALID_INPUT))

    def test_file_read_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"
            root.mkdir()
            outside = Path(td) / "outside.txt"
            outside.write_bytes(b"secret")
            link = root / "leak.txt"
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            try:
                os.symlink(outside, link)
            except (OSError, NotImplementedError):
                # This platform cannot create symlinks, so the escape cannot be
                # constructed here. Fail closed on the missing in-scope target
                # instead of reporting a pass without any assertion; the symlink
                # escape itself is asserted on every platform that can create one.
                with self.assertRaises(NovaError) as ctx:
                    execute_module(module, None, {"f": grant}, {"path": "missing.txt"})
                self.assertEqual(ctx.exception.code, ErrorCode.EXECUTION_ERROR)
                return
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "leak.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)


    def test_file_read_rejects_final_symlink_swap_after_path_preflight(self):
        from nova.files import read_file_bytes

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scope"
            root.mkdir()
            target = root / "allowed.txt"
            outside = Path(td) / "outside.txt"
            target.write_bytes(b"inside")
            outside.write_bytes(b"outside")

            def swap_after_preflight(scope_root, requested, where):
                checked = target.resolve(strict=True)
                target.unlink()
                try:
                    target.symlink_to(outside)
                except (OSError, NotImplementedError):
                    self.skipTest("symlink creation is not permitted")
                return checked

            with patch("nova.files._resolve_scoped_path", side_effect=swap_after_preflight):
                with self.assertRaises(NovaError) as ctx:
                    read_file_bytes(str(root), "allowed.txt", 32, "test", max_array_length=64)
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_intermediate_directory_symlink_swap(self):
        from nova.files import read_file_bytes

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scope"
            nested = root / "nested"
            outside = Path(td) / "outside"
            nested.mkdir(parents=True)
            outside.mkdir()
            target = nested / "allowed.txt"
            external = outside / "allowed.txt"
            target.write_bytes(b"inside")
            external.write_bytes(b"outside")

            def swap_after_preflight(scope_root, requested, where):
                checked = target.resolve(strict=True)
                nested.rename(root / "nested-original")
                try:
                    nested.symlink_to(outside, target_is_directory=True)
                except (OSError, NotImplementedError):
                    self.skipTest("directory symlink creation is not permitted")
                return checked

            with patch("nova.files._resolve_scoped_path", side_effect=swap_after_preflight):
                with self.assertRaises(NovaError) as ctx:
                    read_file_bytes(str(root), "nested/allowed.txt", 32, "test",
                                    max_array_length=64)
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_enforces_max_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "big.txt").write_bytes(b"0123456789abcdef")
            module = parse_text(FILE_READ)  # max 16
            grant = Capability("File.Read", scope=str(root))
            self.assertEqual(execute_module(module, None, {"f": grant}, {"path": "big.txt"})["data"], list(b"0123456789abcdef"))
            (root / "big.txt").write_bytes(b"0123456789abcdefX")
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "big.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.LIMIT_EXCEEDED)

    def test_file_read_rejects_negative_max_bytes(self):
        source = """
graph g {
  capability f: File.Read
  input path: str
  max: i32 = const -1
  data: bytes = core.file.read.bytes(path: path, max_bytes: max) using f
  out data = data
}
"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(source)
            grant = Capability("File.Read", scope=str(root))
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_file_read_grant_without_scope_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read")  # authority granted, but no scope root
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_file_read_rejects_relative_scope_root(self):
        module = parse_text(FILE_READ)
        grant = Capability("File.Read", scope="relative/root")
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_scope_root_that_is_not_a_directory(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root / "hello.txt"))
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_directory_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "sub").mkdir()
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "sub"})
            self.assertEqual(ctx.exception.code, ErrorCode.EXECUTION_ERROR)

    def test_file_read_wrong_authority_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": Capability("Trace.Write")}, {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_file_read_rejects_revoked_capability(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root), revoked=True)
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, None, {"f": grant}, {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_REVOKED)

    def test_file_read_cancellation_fails_closed_before_read(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hello")
            module = parse_text(FILE_READ)
            grant = Capability("File.Read", scope=str(root))
            for executor in (execute_module, execute_module_compiled):
                with self.subTest(executor=executor.__name__):
                    with self.assertRaises(NovaError) as ctx:
                        executor(module, None, {"f": grant}, {"path": "hello.txt"},
                                 cancelled=lambda: True)
                    self.assertEqual(ctx.exception.code, ErrorCode.CANCELLED)

    def test_unordered_file_reads_rejected_by_validator(self):
        module = parse_text("""
graph g {
  capability f: File.Read
  input p1: str
  input p2: str
  max: i32 = const 4
  a: bytes = core.file.read.bytes(path: p1, max_bytes: max) using f
  b: bytes = core.file.read.bytes(path: p2, max_bytes: max) using f
  out a = a
  out b = b
}
""")
        with self.assertRaisesRegex(NovaError, "ordering"):
            validate_module(module)

    def test_pybackend_file_read_matches_interpreter(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hi")
            module = parse_text("""
graph g {
  capability f: File.Read
  path: str = const "hello.txt"
  max: i32 = const 8
  data: bytes = core.file.read.bytes(path: path, max_bytes: max) using f
  out data = data
}
""")
            grant = Capability("File.Read", scope=str(root))
            expected = {"data": [104, 105]}
            self.assertEqual(execute_module(module, None, {"f": grant}), expected)
            self.assertEqual(execute_module_compiled(module, None, {"f": grant}), expected)

    def test_pybackend_file_read_fails_closed_without_scope(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "hello.txt").write_bytes(b"hi")
            module = parse_text(FILE_READ)
            with self.assertRaises(NovaError) as ctx:
                execute_module_compiled(module, None, {"f": Capability("File.Read")},
                                        {"path": "hello.txt"})
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_audio_read_not_supported_yet(self):
        # Audio.Read is a contract-only name in S3-2; no runtime op is registered.
        module = parse_text("""
graph g {
  capability a: Audio.Read
  x: i32 = const 1
  out x = x
}
""")
        # Declaring an unused capability is allowed structurally; execution should fail closed
        # when not granted (capability check happens at graph entry).
        with self.assertRaises(NovaError) as ctx:
            execute_module(module)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_audio_read_operation_is_not_registered(self):
        module = parse_text("""
graph g {
  capability a: Audio.Read
  input p: str
  m: i32 = const 4
  x: bytes = core.audio.read.frames(path: p, max_frames: m) using a
  out x = x
}
""")
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertIn("unknown operation", str(ctx.exception))

    def test_wasm_rejects_file_read_effect(self):
        from nova import wasm
        module = parse_text(FILE_READ)
        with self.assertRaises(wasm.WasmUnsupported):
            wasm.compile_graph(module)


if __name__ == "__main__":
    unittest.main()
