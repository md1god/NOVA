import json
import os
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from nova.server import make_handler


TOKEN = "test-token-" + ("x" * 40)
MODULE = {
    "format": "nova.graph/0.1",
    "graphs": [{
        "name": "sum",
        "nodes": [
            {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 19}},
            {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 23}},
            {"id": "sum", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "i32"}, "attributes": {}},
        ],
        "outputs": {"answer": "sum.value"},
    }],
}


class NovaBridgeHTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(TOKEN, {"https://explorer.example"}))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        payload = None if body is None else json.dumps(body).encode()
        conn.request(method, path, body=payload, headers=headers or {})
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, dict(response.getheaders()), json.loads(data) if data else None

    def test_executes_valid_graph_with_token(self):
        status, _, data = self.request("POST", "/v1/run", {"module": MODULE}, {
            "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
            "Content-Length": str(len(json.dumps({"module": MODULE}).encode())),
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["result"], {"answer": 42})

    def test_rejects_missing_token(self):
        body = json.dumps({"module": MODULE}).encode()
        status, _, data = self.request("POST", "/v1/run", {"module": MODULE}, {
            "Content-Type": "application/json", "Content-Length": str(len(body)),
        })
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "unauthorized")

    def test_rejects_unlisted_origin(self):
        body = json.dumps({"module": MODULE}).encode()
        status, _, data = self.request("POST", "/v1/run", {"module": MODULE}, {
            "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
            "Content-Length": str(len(body)), "Origin": "https://evil.example",
        })
        self.assertEqual(status, 403)
        self.assertEqual(data["error"], "origin_not_allowed")


    def test_preflight_allows_authenticated_health_get(self):
        status, headers, _ = self.request("OPTIONS", "/health", headers={
            "Origin": "https://explorer.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        })
        self.assertEqual(status, 204)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://explorer.example")
        self.assertIn("GET", headers.get("Access-Control-Allow-Methods", ""))

    def test_allowed_origin_receives_cors_header_on_health_response(self):
        status, headers, data = self.request("GET", "/health", headers={
            "Origin": "https://explorer.example",
            "Authorization": "Bearer " + TOKEN,
        })
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://explorer.example")
        self.assertTrue(data["ok"])

    def test_rejects_non_loopback_host_header(self):
        status, _, data = self.request("GET", "/health", headers={
            "Authorization": "Bearer " + TOKEN, "Host": "attacker.example:8765",
        })
        self.assertEqual(status, 403)
        self.assertEqual(data["error"], "host_not_allowed")

    def test_accepts_localhost_host_header(self):
        status, _, _ = self.request("GET", "/health", headers={
            "Authorization": "Bearer " + TOKEN, "Host": "localhost:8765",
        })
        self.assertEqual(status, 200)

    def test_handler_sets_socket_timeout(self):
        self.assertGreater(make_handler(TOKEN, set()).timeout, 0)

    def test_effectful_graph_is_not_granted_authority_over_http(self):
        module = {"format": "nova.graph/0.1", "graphs": [{
            "name": "g", "capabilities": {"log": "Trace.Write"},
            "nodes": [
                {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                {"id": "t", "op": "core.i32.trace", "version": 1, "inputs": {"value": "a.value"}, "outputs": {"value": "i32"}, "attributes": {}, "capability": "log"},
            ],
            "outputs": {"r": "t.value"}}]}
        body = json.dumps({"module": module}).encode()
        status, _, data = self.request("POST", "/v1/run", {"module": module}, {
            "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
            "Content-Length": str(len(body)),
        })
        self.assertEqual(status, 422)
        self.assertIn("not granted", data["detail"])

    def test_inputs_are_passed_and_validated(self):
        module = {"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": [
            {"id": "x", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
            {"id": "s", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "x.value", "right": "x.value"},
             "outputs": {"value": "i32"}, "attributes": {}}], "outputs": {"r": "s.value"}}]}

        def post(payload):
            body = json.dumps(payload).encode()
            return self.request("POST", "/v1/run", payload, {
                "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
                "Content-Length": str(len(body))})

        status, _, data = post({"module": module, "inputs": {"x": 21}})
        self.assertEqual((status, data["result"]), (200, {"r": 42}))
        status, _, data = post({"module": module})
        self.assertEqual(status, 422)
        self.assertIn("missing input", data["detail"])
        status, _, data = post({"module": module, "inputs": [21]})
        self.assertEqual((status, data["error"]), (400, "inputs_must_be_object"))
        status, _, data = post({"module": module, "inputs": {"x": "21"}})
        self.assertEqual(status, 422)

    def test_rejects_invalid_graph(self):
        bad = {"module": {"format": "wrong", "graphs": []}}
        body = json.dumps(bad).encode()
        status, _, data = self.request("POST", "/v1/run", bad, {
            "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json",
            "Content-Length": str(len(body)),
        })
        self.assertEqual(status, 422)
        self.assertEqual(data["error"], "nova_validation_or_execution_error")


if __name__ == "__main__":
    unittest.main()
