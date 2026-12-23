import json
import subprocess
import sys
import unittest
from pathlib import Path

from nova.core import NovaError, execute_module
from nova.pybackend import compile_graph
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
SRC = """
graph g {
  input x: i32
  input flag: bool
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  pick: i32 = core.bool.select(condition: flag, if_true: y, if_false: x)
  out r = pick
}
"""


class InputTests(unittest.TestCase):
    def test_same_graph_runs_with_different_inputs(self):
        module = parse_text(SRC)
        compiled = compile_graph(module)
        for inputs, expected in [({"x": 1, "flag": True}, 2), ({"x": 1, "flag": False}, 1), ({"x": -5, "flag": True}, -4)]:
            self.assertEqual(execute_module(module, None, None, inputs), {"r": expected})
            self.assertEqual(compiled.run(None, inputs), {"r": expected})

    def test_inputs_are_not_mutated_and_must_be_a_mapping(self):
        module = parse_text(SRC)
        inputs = {"x": 1, "flag": True}
        execute_module(module, None, None, inputs)
        self.assertEqual(inputs, {"x": 1, "flag": True})
        with self.assertRaises(NovaError):
            execute_module(module, None, None, [1, True])

    def test_input_type_must_be_declared_supported(self):
        module = parse_text("graph g {\n  input x: u32\n  out r = x\n}")
        with self.assertRaises(NovaError):
            execute_module(module, None, None, {"x": 1})

    def test_input_node_rejects_inputs_and_attributes(self):
        module = parse_text("graph g {\n  input x: i32\n  out r = x\n}")
        module["graphs"][0]["nodes"][0]["attributes"] = {"value": 1}
        with self.assertRaises(NovaError):
            execute_module(module, None, None, {"x": 1})

    def test_cli_input_flag_both_backends(self):
        for backend in ("interpreter", "python"):
            out = subprocess.run(
                [sys.executable, "-m", "nova.cli", str(ROOT / "examples" / "inputs.nova"),
                 "--input", "x=40", "--input", "y=2", "--backend", backend],
                capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")}, check=True)
            self.assertEqual(json.loads(out.stdout), {"sum": 42})
        bad = subprocess.run(
            [sys.executable, "-m", "nova.cli", str(ROOT / "examples" / "inputs.nova"), "--input", "x=abc"],
            capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(bad.returncode, 2)
        missing = subprocess.run(
            [sys.executable, "-m", "nova.cli", str(ROOT / "examples" / "inputs.nova"), "--input", "x=1"],
            capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(missing.returncode, 2)
        self.assertIn("missing input", missing.stderr)


if __name__ == "__main__":
    unittest.main()
