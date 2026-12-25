import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def tracked_text_paths():
    # Scan tracked Markdown/docs/readmes for control-char corruption (issue #151).
    git = 'git'
    for candidate in ('git', r'C:\Program Files\Git\cmd\git.exe'):
        try:
            out = subprocess.check_output([candidate, 'ls-files'], cwd=ROOT, text=True)
            git = candidate
            break
        except Exception:
            continue
    else:
        out = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True)
    paths = []
    for rel in out.splitlines():
        rel_l = rel.lower()
        if rel_l.endswith('.md') or rel_l.startswith('docs/') or rel_l.startswith('readme'):
            paths.append(ROOT / rel)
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
                    snippet = data[start:end].replace(b'\n', b'\\n')
                    bad.append(f"{path.relative_to(ROOT)}@{i}: byte=0x{b:02x} context={snippet!r}")
                    break
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
