import os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class BuildCliExecutableTests(unittest.TestCase):
    def test_builds_linux_zipapp_and_windows_launcher(self):
        with tempfile.TemporaryDirectory() as td:
            proc = subprocess.run([sys.executable, str(ROOT/"tools/build_cli_executable.py"), "--out", td], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
            nova = Path(td)/"nova"
            cmd = Path(td)/"nova.cmd"
            self.assertTrue(nova.exists())
            self.assertTrue(os.access(nova, os.X_OK))
            self.assertTrue(cmd.exists())
            self.assertIn("python -m nova.cli", cmd.read_text())
            # execute linux artifact
            p2 = subprocess.run([str(nova), "--help"], capture_output=True, text=True)
            self.assertEqual(p2.returncode, 0, p2.stdout+p2.stderr)
            self.assertIn("--json", p2.stdout)

if __name__ == "__main__":
    unittest.main()
