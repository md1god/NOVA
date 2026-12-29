import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from nova.build import main

ROOT = Path(__file__).resolve().parent.parent


class NovaBuildTests(unittest.TestCase):
    def test_builds_nova_text_to_webassembly(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "addition.wasm"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                status = main([str(ROOT / "examples" / "add.nova"), "--output", str(output)])
            self.assertEqual(status, 0)
            binary = output.read_bytes()
            self.assertTrue(binary.startswith(b"\x00asm\x01\x00\x00\x00"))
            self.assertIn("built graph 'main' for wasm32", stdout.getvalue())

    def test_existing_output_is_not_overwritten_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "program.wasm"
            output.write_bytes(b"keep")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main([str(ROOT / "examples" / "add.nova"), "-o", str(output)])
            self.assertEqual(status, 2)
            self.assertEqual(output.read_bytes(), b"keep")
            self.assertIn("pass --force", stderr.getvalue())

    def test_force_replaces_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "program.wasm"
            output.write_bytes(b"old")
            status = main([
                str(ROOT / "examples" / "add.nova"), "-o", str(output), "--force"
            ])
            self.assertEqual(status, 0)
            self.assertTrue(output.read_bytes().startswith(b"\x00asm\x01\x00\x00\x00"))

    def test_unsupported_type_fails_closed_without_artifact(self):
        source = (
            "graph main {\n"
            "  value: f64 = const 1.5\n"
            "  out value = value\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "unsupported.nova"
            output = Path(directory) / "unsupported.wasm"
            module.write_text(source, encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main([str(module), "-o", str(output)])
            self.assertEqual(status, 2)
            self.assertFalse(output.exists())
            self.assertIn("unsupported by the wasm backend", stderr.getvalue())

    def test_missing_output_directory_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "missing" / "program.wasm"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main([str(ROOT / "examples" / "add.nova"), "-o", str(output)])
            self.assertEqual(status, 2)
            self.assertFalse(output.parent.exists())
            self.assertIn("Output directory does not exist", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
