import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from nova.cli import main as cli_main

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, "-m", "nova.cli", *args], capture_output=True, text=True,
                          cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""})


class CliErrors(unittest.TestCase):
    def test_missing_file_and_directory(self):
        r = run("does-not-exist.nova")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Module file not found", r.stderr)
        r = run(str(ROOT / "examples"))
        self.assertIn("is a directory", r.stderr)

    def test_invalid_path_probe_value_errors_are_reported_without_tracebacks(self):
        for method in ("is_dir", "exists"):
            stderr = StringIO()
            with self.subTest(method=method), patch("sys.argv", ["nova", "bad\x00path"]), redirect_stderr(stderr):
                if method == "is_dir":
                    with patch("nova.cli.Path.is_dir", side_effect=ValueError("embedded null byte")):
                        status = cli_main()
                else:
                    with patch("nova.cli.Path.is_dir", return_value=False), \
                         patch("nova.cli.Path.exists", side_effect=ValueError("embedded null byte")):
                        status = cli_main()
            self.assertEqual(status, 2)
            self.assertIn("Invalid module path", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_duplicate_input_is_an_error(self):
        r = run("examples/inputs.nova", "--input", "x=1", "--input", "x=2", "--input", "y=1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Duplicate --input 'x'", r.stderr)

    def test_inline_json_module_still_accepted(self):
        r = run('{"format": "nova.graph/0.1", "graphs": []}')
        self.assertNotIn("Module file not found", r.stderr)

    def test_long_inline_json_bypasses_filename_probe(self):
        raw = '{"format":"nova.graph/0.1","graphs":[],"padding":"' + ("x" * 5000) + '"}'
        stderr = StringIO()
        with patch("sys.argv", ["nova", raw]), \
             patch("nova.cli.Path.exists", side_effect=AssertionError("unexpected path probe")), \
             redirect_stderr(stderr):
            status = cli_main()
        self.assertEqual(status, 2)
        self.assertNotIn("Module file not found", stderr.getvalue())
        self.assertNotIn("Invalid module path", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_normal_run(self):
        r = run("examples/inputs.nova", "--input", "x=40", "--input", "y=2")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"sum": 42', r.stdout)


if __name__ == "__main__":
    unittest.main()
