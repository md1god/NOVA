import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nova.conformance import main as conformance_main
from nova.core import execute_module
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src")}


class NodeTraceTests(unittest.TestCase):
    def test_trace_lists_nodes_in_execution_order_with_values(self):
        module = parse_text("graph g {\n  a: i32 = const 2\n  b: i32 = core.i32.mul.checked(left: a, right: a)\n  out r = b\n}")
        trace = []
        result = execute_module(module, node_trace=trace)
        self.assertEqual(result, {"r": 4})
        self.assertEqual(trace, [("a", "core.const", 2), ("b", "core.i32.mul.checked", 4)])

    def test_trace_is_optional_and_does_not_change_results(self):
        module = parse_text("graph g {\n  a: i32 = const 2\n  out r = a\n}")
        self.assertEqual(execute_module(module), execute_module(module, node_trace=[]))

    def test_cli_trace_nodes(self):
        out = subprocess.run([sys.executable, "-m", "nova.cli", str(ROOT / "examples" / "add.nova"), "--trace-nodes"],
                             capture_output=True, text=True, env=ENV, check=True)
        self.assertEqual(json.loads(out.stdout), {"answer": 42})
        self.assertIn("node sum [core.i32.add.checked] = 42", out.stderr)
        bad = subprocess.run([sys.executable, "-m", "nova.cli", str(ROOT / "examples" / "add.nova"),
                              "--trace-nodes", "--backend", "python"], capture_output=True, text=True, env=ENV)
        self.assertEqual(bad.returncode, 2)


class ConformanceCliTests(unittest.TestCase):
    def test_both_backends_pass_the_repository_suite(self):
        for backend in ("interpreter", "python"):
            self.assertEqual(conformance_main([str(ROOT / "conformance"), "--backend", backend]), 0)

    def test_failure_is_reported_with_exit_code_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "valid" / "wrong.nova").write_text("graph g {\n  a: i32 = const 1\n  out r = a\n}\n", encoding="utf-8")
            (root / "valid" / "wrong.expected.json").write_text('{"result": {"r": 2}}', encoding="utf-8")
            self.assertEqual(conformance_main([str(root)]), 1)

    def test_missing_or_empty_directory_exit_code_2(self):
        self.assertEqual(conformance_main(["/nonexistent-nova-fixtures"]), 2)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(conformance_main([tmp]), 2)

    def test_module_entry_point_runs(self):
        out = subprocess.run([sys.executable, "-m", "nova.conformance", str(ROOT / "conformance")],
                             capture_output=True, text=True, env=ENV)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("cases conform", out.stdout)


if __name__ == "__main__":
    unittest.main()
