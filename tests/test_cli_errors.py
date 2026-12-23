import subprocess
import sys
import unittest
from pathlib import Path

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

    def test_duplicate_input_is_an_error(self):
        r = run("examples/inputs.nova", "--input", "x=1", "--input", "x=2", "--input", "y=1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Duplicate --input 'x'", r.stderr)

    def test_inline_json_module_still_accepted(self):
        r = run('{"format": "nova.graph/0.1", "graphs": []}')
        self.assertNotIn("Module file not found", r.stderr)

    def test_normal_run(self):
        r = run("examples/inputs.nova", "--input", "x=40", "--input", "y=2")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"sum": 42', r.stdout)


if __name__ == "__main__":
    unittest.main()
