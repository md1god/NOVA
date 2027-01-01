import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RoadmapProgressTests(unittest.TestCase):
    def test_checked_in_progress_matches_records(self):
        result = subprocess.run(
            [sys.executable, "tools/roadmap_progress.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_counts_partition_all_tasks(self):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import roadmap_progress
        finally:
            sys.path.pop(0)
        tasks = roadmap_progress.load_tasks()
        counts, rows = roadmap_progress.compute(tasks)
        self.assertEqual(counts["total"], len(tasks))
        self.assertEqual(len(rows), len(tasks))
        self.assertEqual(
            counts["complete"] + counts["partial"] + counts["not_started"],
            counts["total"],
        )
        for task, status, evidence in rows:
            if status == "not_started":
                self.assertEqual(evidence, "no docs/changes record")
            else:
                self.assertEqual(evidence, f"docs/changes/{task['id']}.md")


if __name__ == "__main__":
    unittest.main()
