import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

from nova import DEFAULT_LIMITS, Limits, NovaError, execute_module, validate_module
from nova.pybackend import compile_graph
from nova.server import make_handler
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent


def const(node_id):
    return {"id": node_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"},
            "attributes": {"value": 1}}


def module(graphs):
    return {"format": "nova.graph/0.1", "graphs": graphs}


def graph(name, nodes, **extra):
    return {"name": name, "nodes": nodes, "outputs": {}, **extra}


class LimitTests(unittest.TestCase):
    def test_defaults_accept_ordinary_modules(self):
        validate_module(module([graph("g", [const("a")])]))

    def test_node_count_per_graph(self):
        tight = Limits(max_nodes_per_graph=3)
        validate_module(module([graph("g", [const(f"n{i}") for i in range(3)])]), tight)
        with self.assertRaises(NovaError) as ctx:
            validate_module(module([graph("g", [const(f"n{i}") for i in range(4)])]), tight)
        self.assertIn("limit of 3", str(ctx.exception))

    def test_total_nodes_graph_count_identifiers_and_capabilities(self):
        two = module([graph("a", [const("x"), const("y")]), graph("b", [const("x"), const("y")])])
        with self.assertRaises(NovaError):
            validate_module(two, Limits(max_total_nodes=3))
        with self.assertRaises(NovaError):
            validate_module(two, Limits(max_graphs=1))
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", [const("n" * 11)])]), Limits(max_identifier_length=10))
        with self.assertRaises(NovaError):
            validate_module(module([graph("g" * 11, [])]), Limits(max_identifier_length=10))
        caps = {f"c{i}": "Trace.Write" for i in range(3)}
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", [], capabilities=caps)]), Limits(max_capabilities_per_graph=2))

    def test_oversized_graph_is_rejected_before_expensive_work(self):
        nodes = [const(f"n{i}") for i in range(DEFAULT_LIMITS.max_nodes_per_graph + 1)]
        start = time.monotonic()
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", nodes)]))
        self.assertLess(time.monotonic() - start, 1.0)

    def test_limits_apply_to_interpreter_and_backend(self):
        m = module([graph("g", [const("a"), const("b")])])
        tight = Limits(max_nodes_per_graph=1)
        with self.assertRaises(NovaError):
            execute_module(m, limits=tight)
        with self.assertRaises(NovaError):
            compile_graph(m, limits=tight)


class HostileLiteralTests(unittest.TestCase):
    def test_huge_integer_in_text_is_a_nova_error(self):
        with self.assertRaises(NovaError):
            parse_text("graph g {\n  a: i32 = const " + "9" * 5000 + "\n}")

    def test_cli_reports_huge_json_integer_without_traceback(self):
        doc = ('{"format":"nova.graph/0.1","graphs":[{"name":"g","nodes":[{"id":"a","op":"core.const","version":1,'
               '"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":' + "9" * 5000 + "}}]}]}")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.json"
            path.write_text(doc, encoding="utf-8")
            out = subprocess.run([sys.executable, "-m", "nova.cli", str(path)], capture_output=True, text=True,
                                 env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("Traceback", out.stderr)


TOKEN = "limits-token-" + "x" * 40


class HostileRequestTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(TOKEN, set()))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def post(self, raw: bytes):
        conn = HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        conn.request("POST", "/v1/run", body=raw, headers={
            "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json", "Content-Length": str(len(raw))})
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data

    def test_deeply_nested_json_is_a_400_not_a_500(self):
        status, data = self.post(b'{"module":' + b"[" * 100000 + b"]" * 100000 + b"}")
        self.assertEqual((status, data["error"]), (400, "invalid_json"))

    def test_huge_integer_is_a_400_not_a_500(self):
        status, data = self.post(b'{"module":{},"inputs":{"x":' + b"9" * 5000 + b"}}")
        self.assertEqual((status, data["error"]), (400, "invalid_json"))

    def test_ordinary_module_still_runs_over_http(self):
        m = module([graph("g", [const(f"n{i}") for i in range(10)])])
        status, _ = self.post(json.dumps({"module": m}).encode())
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
