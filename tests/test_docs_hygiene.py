import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def tracked_text_paths():
    # Prefer the index when available. Sandboxed test runs may intentionally lack
    # access to the worktree's common Git directory, so fall back to a safe walk.
    try:
        out = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True)
    except (OSError, subprocess.SubprocessError):
        paths = []
        excluded_dirs = {".git", ".venv", "venv", "__pycache__", "node_modules"}
        for current, directories, files in os.walk(ROOT, followlinks=False):
            current_path = Path(current)
            directories[:] = [
                name for name in directories
                if name not in excluded_dirs and not (current_path / name).is_symlink()
            ]
            for name in files:
                path = current_path / name
                if path.is_symlink():
                    continue
                relative = path.relative_to(ROOT).as_posix().lower()
                if (relative.endswith(".md") or relative.startswith("docs/")
                        or relative.startswith("readme")):
                    paths.append(path)
        return paths

    paths = []
    for rel in out.splitlines():
        rel_l = rel.lower()
        if rel_l.endswith(".md") or rel_l.startswith("docs/") or rel_l.startswith("readme"):
            path = ROOT / rel
            if not path.is_symlink():
                paths.append(path)
    return paths


class DocsHygieneTests(unittest.TestCase):
    def test_tracked_docs_have_no_disallowed_control_chars(self):
        bad = []
        for path in tracked_text_paths():
            data = path.read_bytes()
            for i, b in enumerate(data):
                if b < 0x20 and b not in (9, 10, 13):
                    start = max(0, i - 30)
                    end = min(len(data), i + 30)
                    snippet = data[start:end].replace(b'\\n', b'\\\\n')
                    bad.append(f"{path.relative_to(ROOT)}@{i}: byte=0x{b:02x} context={snippet!r}")
                    break
        self.assertEqual(bad, [])

    def test_docs_scan_falls_back_when_git_metadata_is_unavailable(self):
        with mock.patch.object(
            subprocess, "check_output",
            side_effect=subprocess.CalledProcessError(128, ["git", "ls-files"]),
        ):
            paths = tracked_text_paths()
        self.assertIn(ROOT / "README.md", paths)
        self.assertTrue(all(not path.is_symlink() for path in paths))


if __name__ == "__main__":
    unittest.main()
