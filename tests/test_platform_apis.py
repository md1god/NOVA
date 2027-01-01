import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.platform_apis import (
    concurrent_map, db_roundtrip, fs_roundtrip, http_get_json, platform_info, run_async_map, tcp_echo_roundtrip,
)


class PlatformApisTests(unittest.TestCase):
    def test_networking_loopback_tcp_and_http(self):
        self.assertEqual(tcp_echo_roundtrip(b"ping"), b"ping")
        r = http_get_json()
        self.assertEqual(r["status"], 200)
        self.assertEqual(r["body"]["ok"], True)
        self.assertEqual(r["body"]["path"], "/ping")

    def test_async_and_concurrency(self):
        self.assertEqual(run_async_map(lambda x: x * 2, [1, 2, 3]), [2, 4, 6])
        self.assertEqual(concurrent_map(lambda x: x + 1, [1, 2, 3]), [2, 3, 4])

    def test_database_interface_sqlite(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "t.db")
            out = db_roundtrip(db)
            self.assertEqual(out, {"ok": True, "value": "world"})

    def test_platform_apis(self):
        info = platform_info()
        self.assertTrue(info["os"])
        self.assertTrue(info["pid"] > 0)
        with tempfile.TemporaryDirectory() as td:
            p = str(Path(td) / "a" / "b.txt")
            out = fs_roundtrip(p, "hello")
            self.assertTrue(out["exists"])
            self.assertEqual(out["content"], "hello")

    def test_cli_real_path_all(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "t.db")
            fs = str(Path(td) / "f.txt")
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            proc = subprocess.run([sys.executable, str(ROOT / "tools" / "nova_platform.py"), "all", "--db", db, "--fs", fs],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out["networking"]["tcp_echo"], "ping")
            self.assertEqual(out["networking"]["http"]["status"], 200)
            self.assertEqual(out["async_concurrency"]["async_map"], [2, 4, 6])
            self.assertEqual(out["database"]["value"], "world")
            self.assertEqual(out["platform"]["fs"]["content"], "hello")


if __name__ == "__main__":
    unittest.main()