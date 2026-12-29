import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from nova import native
from nova.core import NovaError, execute_module, load_module
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
CC = native.compiler_path()


@unittest.skipUnless(CC, "a host C compiler (cc/clang/gcc) is not installed")
class NativeAOTTests(unittest.TestCase):
    def build(self, source, directory, name="program"):
        module = load_module(source) if isinstance(source, Path) else parse_text(source)
        output = Path(directory) / name
        native.build_executable(module, output)
        return output, module

    def run_program(self, executable, *args):
        return subprocess.run(
            [str(executable), *map(str, args)],
            capture_output=True, text=True, check=False, timeout=5,
        )

    def test_builds_nova_text_into_host_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(ROOT / "examples" / "add.nova", directory)
            result = self.run_program(executable)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"answer": 42})

    def test_input_arguments_match_reference_interpreter(self):
        source = """module inputs
graph main {
  input x: i32
  input y: i32
  sum: i32 = core.i32.add.checked(left: x, right: y)
  out result = sum
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, module = self.build(source, directory)
            result = self.run_program(executable, 40, 2)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), execute_module(module, {"x": 40, "y": 2}))

    def test_wrapping_arithmetic_uses_twos_complement_semantics(self):
        source = """graph main {
  max: i32 = const 2147483647
  one: i32 = const 1
  wrapped: i32 = core.i32.add.wrapping(left: max, right: one)
  out value = wrapped
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(source, directory)
            result = self.run_program(executable)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"value": -2147483648})

    def test_checked_overflow_is_a_runtime_error(self):
        source = """graph main {
  max: i32 = const 2147483647
  one: i32 = const 1
  bad: i32 = core.i32.add.checked(left: max, right: one)
  out value = bad
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(source, directory)
            result = self.run_program(executable)
            self.assertEqual(result.returncode, 2)
            self.assertIn("checked arithmetic overflow", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_division_by_zero_is_a_runtime_error(self):
        source = """graph main {
  one: i32 = const 1
  zero: i32 = const 0
  bad: i32 = core.i32.div.checked(left: one, right: zero)
  out value = bad
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(source, directory)
            result = self.run_program(executable)
            self.assertEqual(result.returncode, 2)
            self.assertIn("division by zero", result.stderr)

    def test_bool_inputs_and_outputs(self):
        source = """graph main {
  input flag: bool
  no: bool = const false
  result: bool = core.bool.or(left: flag, right: no)
  out value = result
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(source, directory)
            yes = self.run_program(executable, "true")
            no = self.run_program(executable, "false")
            self.assertEqual(json.loads(yes.stdout), {"value": True})
            self.assertEqual(json.loads(no.stdout), {"value": False})

    def test_invalid_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(ROOT / "examples" / "inputs.nova", directory)
            result = self.run_program(executable, "not-an-int", 2)
            self.assertEqual(result.returncode, 64)
            self.assertIn("invalid i32 input x", result.stderr)

    def test_unsupported_type_fails_before_creating_artifact(self):
        source = """graph main {
  value: f64 = const 1.5
  out value = value
}
"""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "unsupported"
            with self.assertRaisesRegex(native.NativeUnsupported, "does not support type 'f64'"):
                native.build_executable(parse_text(source), output)
            self.assertFalse(output.exists())

    def test_existing_output_is_not_overwritten_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "program"
            output.write_bytes(b"preserve")
            with self.assertRaisesRegex(NovaError, "pass --force"):
                native.build_executable(load_module(ROOT / "examples" / "add.nova"), output)
            self.assertEqual(output.read_bytes(), b"preserve")

    def test_force_replaces_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "program"
            output.write_bytes(b"old")
            native.build_executable(load_module(ROOT / "examples" / "add.nova"), output, force=True)
            result = self.run_program(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"answer": 42})

    def test_compiler_failure_does_not_publish_partial_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "program"
            with self.assertRaisesRegex(NovaError, "No host C compiler found"):
                native.build_executable(
                    load_module(ROOT / "examples" / "add.nova"), output,
                    compiler="nova-no-such-compiler-should-exist",
                )
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
