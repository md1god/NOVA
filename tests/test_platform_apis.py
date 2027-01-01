import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.core import Capability, execute_module, validate_module
from nova.errors import ErrorCode, NovaError
from nova.receipt import make_receipt, verify_receipt
from nova.platform_apis import (
    concurrent_map, db_roundtrip, fs_roundtrip, http_get_json, platform_info, run_async_map, tcp_echo_roundtrip,
)
from nova.pybackend import execute_module_compiled
from nova.text import parse_text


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

    def test_nova_networking_ops_are_capability_gated_and_reachable(self):
        tcp = parse_text("""
graph g {
  capability net: Network.Client
  input message: bytes
  echoed: bytes = core.net.tcp.echo(message: message) using net
  out echo = echoed
}
""")
        with self.assertRaises(NovaError) as missing:
            execute_module(tcp, inputs={"message": [112, 105, 110, 103]})
        self.assertEqual(missing.exception.code, ErrorCode.CAPABILITY_MISSING)
        with self.assertRaises(NovaError) as bad_scope:
            execute_module(tcp, None, {"net": Capability("Network.Client")}, {"message": [112, 105, 110, 103]})
        self.assertEqual(bad_scope.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        grants = {"net": Capability("Network.Client", scope="loopback")}
        inputs = {"message": [112, 105, 110, 103]}
        expected = {"echo": [112, 105, 110, 103]}
        self.assertEqual(execute_module(tcp, None, grants, inputs), expected)
        self.assertEqual(execute_module_compiled(tcp, None, grants, inputs), expected)

        http = parse_text("""
graph g {
  capability net: Network.Client
  path: str = const "/ping"
  body: str = core.net.http.get(path: path) using net
  out body = body
}
""")
        got = execute_module(http, None, grants)
        self.assertEqual(json.loads(got["body"]), {"ok": True, "path": "/ping"})
        self.assertEqual(execute_module_compiled(http, None, grants), got)

    def test_nova_async_and_concurrency_ops_are_capability_gated_and_reachable(self):
        async_mod = parse_text("""
graph g {
  capability conc: Concurrency.Spawn
  items: str = const "[1, 2, 3]"
  transform: str = const "double"
  mapped: str = core.async.map(items: items, transform: transform) using conc
  out mapped = mapped
}
""")
        with self.assertRaises(NovaError) as missing:
            execute_module(async_mod)
        self.assertEqual(missing.exception.code, ErrorCode.CAPABILITY_MISSING)
        grants = {"conc": Capability("Concurrency.Spawn")}
        self.assertEqual(json.loads(execute_module(async_mod, None, grants)["mapped"]), [2, 4, 6])
        self.assertEqual(execute_module_compiled(async_mod, None, grants), execute_module(async_mod, None, grants))

        concurrent = parse_text("""
graph g {
  capability conc: Concurrency.Spawn
  items: str = const "[1, 2, 3]"
  transform: str = const "increment"
  workers: i32 = const 2
  mapped: str = core.concurrent.map(items: items, transform: transform, workers: workers) using conc
  out mapped = mapped
}
""")
        self.assertEqual(json.loads(execute_module(concurrent, None, grants)["mapped"]), [2, 3, 4])
        self.assertEqual(execute_module_compiled(concurrent, None, grants), execute_module(concurrent, None, grants))

    def test_nova_database_op_uses_scoped_capability(self):
        db_mod = parse_text("""
graph g {
  capability db: Database.ReadWrite
  input path: str
  key: str = const "hello"
  value: str = const "world"
  got: str = core.db.sqlite.roundtrip(path: path, key: key, value: value) using db
  out value = got
}
""")
        with tempfile.TemporaryDirectory() as td:
            grants = {"db": Capability("Database.ReadWrite", scope=td)}
            self.assertEqual(execute_module(db_mod, None, grants, {"path": "t.db"}), {"value": "world"})
            self.assertEqual(execute_module_compiled(db_mod, None, grants, {"path": "t.db"}), {"value": "world"})
            self.assertTrue((Path(td) / "t.db").exists())
            with self.assertRaises(NovaError) as escape:
                execute_module(db_mod, None, grants, {"path": "../escape.db"})
            self.assertEqual(escape.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
            self.assertFalse((Path(td).parent / "escape.db").exists())
            with self.assertRaises(NovaError) as no_scope:
                execute_module(db_mod, None, {"db": Capability("Database.ReadWrite")}, {"path": "t.db"})
            self.assertEqual(no_scope.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_nova_platform_info_op_is_capability_gated_and_reachable(self):
        platform_mod = parse_text("""
graph g {
  capability info: Platform.Info
  p: str = core.platform.info() using info
  out info = p
}
""")
        with self.assertRaises(NovaError) as missing:
            execute_module(platform_mod)
        self.assertEqual(missing.exception.code, ErrorCode.CAPABILITY_MISSING)
        grants = {"info": Capability("Platform.Info")}
        out = execute_module(platform_mod, None, grants)
        info = json.loads(out["info"])
        self.assertEqual(info, {"os": info["os"], "python": info["python"], "machine": info["machine"]})
        self.assertTrue(info["os"])
        self.assertTrue(info["python"])
        self.assertTrue(info["machine"])
        self.assertNotIn("pid", info)
        self.assertNotIn("time", info)
        # wrong authority fails closed
        with self.assertRaises(NovaError) as wrong:
            execute_module(platform_mod, None, {"info": Capability("Trace.Write")})
        self.assertEqual(wrong.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        self.assertEqual(execute_module_compiled(platform_mod, None, grants), out)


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



    def _nova_text_e2e(self, source, *, op, cap_name, authority, grants, inputs=None, expected=None):
        module = parse_text(source)
        orders = validate_module(module)
        self.assertIn("g", orders)

        # Execution is denied without the declared capability grant.
        with self.assertRaises(NovaError) as missing:
            execute_module(module, None, None, inputs)
        self.assertEqual(missing.exception.code, ErrorCode.CAPABILITY_MISSING)
        with self.assertRaises(NovaError) as missing_empty:
            execute_module(module, None, {}, inputs)
        self.assertEqual(missing_empty.exception.code, ErrorCode.CAPABILITY_MISSING)

        # Wrong authority fails closed.
        with self.assertRaises(NovaError) as wrong:
            execute_module(module, None, {cap_name: Capability("Trace.Write")}, inputs)
        self.assertEqual(wrong.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

        # Interpreter and compiled Python backend agree.
        got = execute_module(module, None, grants, inputs)
        if expected is not None:
            self.assertEqual(got, expected)
        self.assertEqual(execute_module_compiled(module, None, grants, inputs), got)

        # Receipt path records the effect assumption and replays on both backends.
        receipt = make_receipt(module, inputs=inputs)
        self.assertEqual(receipt["format"], "nova.receipt/0.3")
        self.assertIn(op, [step["op"] for step in receipt["assumptions"]])
        self.assertEqual(verify_receipt(receipt), [])

        # Validation requires the capability declaration and using binding.
        with self.assertRaises(NovaError):
            validate_module(parse_text(source.replace(f" using {cap_name}", "")))
        return got

    def test_nova_text_e2e_networking_tcp_and_http(self):
        tcp_source = """
graph g {
  capability net: Network.Client
  input message: bytes
  echoed: bytes = core.net.tcp.echo(message: message) using net
  out echo = echoed
}
"""
        tcp_grants = {"net": Capability("Network.Client", scope="loopback")}
        self._nova_text_e2e(
            tcp_source, op="core.net.tcp.echo", cap_name="net", authority="Network.Client",
            grants=tcp_grants, inputs={"message": [112, 105, 110, 103]},
            expected={"echo": [112, 105, 110, 103]},
        )
        http_source = """
graph g {
  capability net: Network.Client
  path: str = const "/ping"
  body: str = core.net.http.get(path: path) using net
  out body = body
}
"""
        self._nova_text_e2e(
            http_source, op="core.net.http.get", cap_name="net", authority="Network.Client",
            grants=tcp_grants, expected={"body": '{"ok":true,"path":"/ping"}'},
        )

    def test_nova_text_e2e_async(self):
        source = """
graph g {
  capability conc: Concurrency.Spawn
  items: str = const "[1, 2, 3]"
  transform: str = const "double"
  mapped: str = core.async.map(items: items, transform: transform) using conc
  out mapped = mapped
}
"""
        grants = {"conc": Capability("Concurrency.Spawn")}
        self._nova_text_e2e(
            source, op="core.async.map", cap_name="conc", authority="Concurrency.Spawn",
            grants=grants, expected={"mapped": "[2,4,6]"},
        )

    def test_nova_text_e2e_concurrency(self):
        source = """
graph g {
  capability conc: Concurrency.Spawn
  items: str = const "[1, 2, 3]"
  transform: str = const "increment"
  workers: i32 = const 2
  mapped: str = core.concurrent.map(items: items, transform: transform, workers: workers) using conc
  out mapped = mapped
}
"""
        grants = {"conc": Capability("Concurrency.Spawn")}
        self._nova_text_e2e(
            source, op="core.concurrent.map", cap_name="conc", authority="Concurrency.Spawn",
            grants=grants, expected={"mapped": "[2,3,4]"},
        )

    def test_nova_text_e2e_database(self):
        source = """
graph g {
  capability db: Database.ReadWrite
  input path: str
  key: str = const "hello"
  value: str = const "world"
  got: str = core.db.sqlite.roundtrip(path: path, key: key, value: value) using db
  out value = got
}
"""
        with tempfile.TemporaryDirectory() as td:
            grants = {"db": Capability("Database.ReadWrite", scope=td)}
            self._nova_text_e2e(
                source, op="core.db.sqlite.roundtrip", cap_name="db", authority="Database.ReadWrite",
                grants=grants, inputs={"path": "receipt.db"}, expected={"value": "world"},
            )
            self.assertTrue((Path(td) / "receipt.db").exists())

    def test_nova_text_e2e_platform(self):
        source = """
graph g {
  capability info: Platform.Info
  p: str = core.platform.info() using info
  out info = p
}
"""
        grants = {"info": Capability("Platform.Info")}
        got = self._nova_text_e2e(
            source, op="core.platform.info", cap_name="info", authority="Platform.Info",
            grants=grants,
        )
        info = json.loads(got["info"])
        self.assertEqual(set(info), {"os", "python", "machine"})
        self.assertTrue(info["os"])
        self.assertTrue(info["python"])
        self.assertTrue(info["machine"])


if __name__ == "__main__":
    unittest.main()