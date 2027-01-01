import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RepositoryCleanTests(unittest.TestCase):
    def _git_status(self):
        # Autopilot runs the preflight suite as a dedicated UID against a
        # runner-owned worktree. Trust only this exact worktree and keep the
        # status inspection read-only (no optional index refresh/lock writes).
        env = os.environ.copy()
        env["GIT_OPTIONAL_LOCKS"] = "0"
        proc = subprocess.run(
            ["git", "-c", f"safe.directory={ROOT}", "--no-optional-locks",
             "status", "--porcelain"],
            cwd=ROOT, capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 0, f"git status failed: {proc.stderr}")
        return proc.stdout

    def test_subprocess_tests_leave_repository_status_unchanged(self):
        before = self._git_status()
        env = os.environ.copy()
        parts = [str(ROOT / "src")]
        if env.get("PYTHONPATH"):
            parts.append(env["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(parts)
        proc = subprocess.run(
            [sys.executable, "-m", "unittest",
             "tests.test_native_report",
             "tests.test_hardware_model",
             "tests.test_independent_implementations",
             "tests.test_bootstrap_stage1"],
            cwd=ROOT, capture_output=True, text=True, env=env, timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        after = self._git_status()
        self.assertEqual(after, before, "tests left repository changes:\n" + after)

    def test_gitignore_covers_build_and_test_artifacts(self):
        ignored = {
            line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        for entry in ("build/", ".tmp/", "bootstrap/rust/target/",
                      "bootstrap/rust/Cargo.lock"):
            self.assertIn(entry, ignored)


if __name__ == "__main__":
    unittest.main()
