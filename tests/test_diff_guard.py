import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import diff_guard  # noqa: E402


class DiffGuardTests(unittest.TestCase):
    def test_flags_removed_assertion(self):
        diff = """diff --git a/tests/test_x.py b/tests/test_x.py
--- a/tests/test_x.py
+++ b/tests/test_x.py
@@ -1,3 +1,2 @@
 def test_x(self):
-    self.assertEqual(got, 1)
     return
"""
        hits = diff_guard.parse_diff(diff)
        self.assertTrue(any(h.kind == "removed-assertion" for h in hits))

    def test_flags_weakened_assertion_count(self):
        diff = """diff --git a/tests/test_x.py b/tests/test_x.py
--- a/tests/test_x.py
+++ b/tests/test_x.py
@@ -1,4 +1,3 @@
 def test_x(self):
-    self.assertEqual(a, 1)
-    self.assertEqual(b, 2)
+    self.assertTrue(a)
"""
        hits = diff_guard.parse_diff(diff)
        kinds = {h.kind for h in hits}
        self.assertTrue("weakened-assertion-count" in kinds or "weakened-assertion-kind" in kinds)

    def test_flags_removed_contract_marker(self):
        diff = """diff --git a/src/nova/core.py b/src/nova/core.py
--- a/src/nova/core.py
+++ b/src/nova/core.py
@@ -1,3 +1,2 @@
-# requires: value must be finite
 def f(x):
     return x
"""
        hits = diff_guard.parse_diff(diff)
        self.assertTrue(any(h.kind == "removed-contract" for h in hits))

    def test_clean_diff_has_no_hits(self):
        diff = """diff --git a/src/nova/core.py b/src/nova/core.py
--- a/src/nova/core.py
+++ b/src/nova/core.py
@@ -1,2 +1,3 @@
 def f(x):
-    return x
+    y = x
+    return y
"""
        self.assertEqual(diff_guard.parse_diff(diff), [])

    def test_cli_range_mode(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["git", "init"], cwd=td, capture_output=True, text=True, check=True)
            subprocess.run(["git", "config", "user.email", "t@t.invalid"], cwd=td, capture_output=True, text=True, check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=td, capture_output=True, text=True, check=True)
            env = dict(os.environ)
            env.pop("GIT_DIR", None)
            env.pop("GIT_WORK_TREE", None)
            subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=td, capture_output=True, text=True, check=True, env=env)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "diff_guard.py"), "--range", "HEAD..HEAD"],
                capture_output=True, text=True, cwd=td, env=env,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("no removed/weakened", proc.stdout)
