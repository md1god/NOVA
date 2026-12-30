"""The merged-PR branch deletion helper is safe when cleanup runs concurrently."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "delete_merged_pr_branch.sh"


class DeleteMergedBranchWorkflowTests(unittest.TestCase):
    def run_helper(self, mode, branch="fix/example"):
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory) / "gh"
            stub.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$*" >> "$FAKE_GH_ARGS"\n'
                'case "$FAKE_GH_MODE" in\n'
                '  success) exit 0 ;;\n'
                '  missing) echo "gh: Reference does not exist (HTTP 422)" >&2; exit 1 ;;\n'
                '  failure) echo "gh: Resource not accessible by integration (HTTP 403)" >&2; exit 1 ;;\n'
                'esac\n',
                encoding="utf-8",
            )
            stub.chmod(0o755)
            args_file = Path(directory) / "args.txt"
            env = os.environ.copy()
            env.update({
                "PATH": directory + os.pathsep + env.get("PATH", ""),
                "GITHUB_REPOSITORY": "md1god/NOVA",
                "BRANCH": branch,
                "FAKE_GH_MODE": mode,
                "FAKE_GH_ARGS": str(args_file),
            })
            result = subprocess.run(
                ["bash", str(SCRIPT)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            recorded_args = (
                args_file.read_text(encoding="utf-8") if args_file.exists() else None
            )
            return result, recorded_args

    def test_success_deletes_the_merged_branch(self):
        result, args_file = self.run_helper("success")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Deleted merged head branch fix/example.", result.stdout)
        self.assertIsNotNone(args_file)
        self.assertIn(
            "--method DELETE repos/md1god/NOVA/git/refs/heads/fix/example",
            args_file,
        )

    def test_missing_ref_from_concurrent_prune_is_success(self):
        result, _ = self.run_helper("missing")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already deleted by concurrent cleanup", result.stdout)

    def test_unrelated_github_api_errors_still_fail(self):
        result, _ = self.run_helper("failure")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Resource not accessible", result.stderr)

    def test_never_attempts_to_delete_main(self):
        result, args_file = self.run_helper("success", branch="main")
        self.assertEqual(result.returncode, 2)
        self.assertIsNone(args_file)


if __name__ == "__main__":
    unittest.main()
