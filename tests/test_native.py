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


class NativeBuildArgumentTests(unittest.TestCase):
    def test_compiler_driver_is_allowlisted(self):
        for compiler in ("/tmp/attacker", "python", "sh", "../cc"):
            with self.subTest(compiler=compiler), self.assertRaisesRegex(NovaError, "one of"):
                native.compiler_path(compiler)

    def test_rpath_custom_search_paths_and_executable_stack_are_rejected(self):
        for flag in (
            "-Wl,-rpath,$ORIGIN", "-Wl,-rpath,/tmp/lib", "-L/tmp/untrusted",
            "-Wl,-z,execstack",
        ):
            with self.subTest(flag=flag), self.assertRaises(NovaError):
                native.validate_link_flags([flag])

    def test_extra_objects_must_be_inside_private_roots_and_single_linked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = root / "trusted.o"
            obj.write_bytes(b"not actually linked by this validation test")
            obj.chmod(0o600)
            self.assertEqual(
                native._validate_extra_objects([obj], trusted_roots=(root,)),
                (obj.resolve(),),
            )
            outside = Path(directory).parent / "outside.o"
            outside.write_bytes(b"untrusted")
            try:
                with self.assertRaisesRegex(NovaError, "private trusted directory"):
                    native._validate_extra_objects([outside], trusted_roots=(root,))
            finally:
                outside.unlink(missing_ok=True)
            if hasattr(Path, "symlink_to"):
                link = root / "linked.o"
                link.symlink_to(obj)
                with self.assertRaisesRegex(NovaError, "symlinks"):
                    native._validate_extra_objects([link], trusted_roots=(root,))
                nested = root / "nested"
                nested.mkdir()
                nested_obj = nested / "inner.o"
                nested_obj.write_bytes(b"inner")
                nested_obj.chmod(0o600)
                parent_link = root / "linked-parent"
                parent_link.symlink_to(nested, target_is_directory=True)
                with self.assertRaisesRegex(NovaError, "symlinks"):
                    native._validate_extra_objects(
                        [parent_link / "inner.o"], trusted_roots=(root,)
                    )

    def test_compiler_timeout_must_be_positive_integer(self):
        for timeout in (0, -1, 1.5, True, "1", None):
            with self.subTest(timeout=timeout):
                with self.assertRaisesRegex(NovaError, "timeout must be a positive integer"):
                    native.build_executable({}, "unused-output", timeout=timeout)


@unittest.skipUnless(CC, "a host C compiler (cc/clang/gcc) is not installed")
class NativeAOTTests(unittest.TestCase):
    def build(self, source, directory, name="program"):
        module = source if isinstance(source, dict) else load_module(source) if isinstance(source, Path) else parse_text(source)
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
            self.assertEqual(json.loads(result.stdout), execute_module(module, inputs={"x": 40, "y": 2}))

    def test_wrapping_arithmetic_uses_twos_complement_semantics(self):
        source = """graph main {
  input x: i32
  input y: i32
  wrapped_add: i32 = core.i32.add.wrapping(left: x, right: y)
  wrapped_sub: i32 = core.i32.sub.wrapping(left: x, right: y)
  wrapped_mul: i32 = core.i32.mul.wrapping(left: x, right: y)
  out add = wrapped_add
  out sub = wrapped_sub
  out mul = wrapped_mul
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(source, directory)
            for x, y in [
                (2147483647, 1),
                (-2147483648, 1),
                (0, -1),
                (-2147483648, -1),
                (2147483647, 2147483647),
                (-2147483648, 2147483647),
            ]:
                result = self.run_program(executable, x, y)
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = {
                    "add": (x + y + 2**31) % 2**32 - 2**31,
                    "sub": (x - y + 2**31) % 2**32 - 2**31,
                    "mul": (x * y + 2**31) % 2**32 - 2**31,
                }
                self.assertEqual(json.loads(result.stdout), expected)

    def test_i32_minimum_division_overflow_and_remainder(self):
        div_source = """graph main {
  minimum: i32 = const -2147483648
  negative_one: i32 = const -1
  quotient: i32 = core.i32.div.checked(left: minimum, right: negative_one)
  out value = quotient
}
"""
        rem_source = """graph main {
  minimum: i32 = const -2147483648
  negative_one: i32 = const -1
  remainder: i32 = core.i32.rem.checked(left: minimum, right: negative_one)
  out value = remainder
}
"""
        with tempfile.TemporaryDirectory() as directory:
            div_executable, div_module = self.build(div_source, directory, "divide")
            with self.assertRaisesRegex(NovaError, "out of range|overflow"):
                execute_module(div_module)
            divided = self.run_program(div_executable)
            self.assertEqual(divided.returncode, 2)
            self.assertIn("checked arithmetic overflow", divided.stderr)
            self.assertEqual(divided.stdout, "")

            rem_executable, rem_module = self.build(rem_source, directory, "remainder")
            expected = execute_module(rem_module)
            remainder = self.run_program(rem_executable)
            self.assertEqual(remainder.returncode, 0, remainder.stderr)
            self.assertEqual(json.loads(remainder.stdout), expected)
            self.assertEqual(expected, {"value": 0})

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
            with self.assertRaisesRegex(NovaError, "Native compiler must be one of"):
                native.build_executable(
                    load_module(ROOT / "examples" / "add.nova"), output,
                    compiler="nova-no-such-compiler-should-exist",
                )
            self.assertFalse(output.exists())

    def test_requires_and_ensures_stop_before_output(self):
        require_source = """graph main {
  input gate: bool
  require gate
  out value = gate
}
"""
        ensure_source = """graph main {
  no: bool = const false
  ensure no
  out value = no
}
"""
        with tempfile.TemporaryDirectory() as directory:
            require_exe, _ = self.build(require_source, directory, "require")
            ensure_exe, _ = self.build(ensure_source, directory, "ensure")
            required = self.run_program(require_exe, "false")
            ensured = self.run_program(ensure_exe)
            self.assertEqual(required.returncode, 2)
            self.assertIn("precondition failed", required.stderr)
            self.assertEqual(ensured.returncode, 2)
            self.assertIn("postcondition failed", ensured.stderr)
            self.assertEqual(required.stdout, "")
            self.assertEqual(ensured.stdout, "")

    def test_differential_integer_and_boolean_operations(self):
        source = """graph main {
  input x: i32
  input y: i32
  input flag: bool
  add: i32 = core.i32.add.checked(left: x, right: y)
  sub: i32 = core.i32.sub.checked(left: x, right: y)
  mul: i32 = core.i32.mul.checked(left: x, right: y)
  div: i32 = core.i32.div.checked(left: x, right: y)
  rem: i32 = core.i32.rem.checked(left: x, right: y)
  wrap: i32 = core.i32.mul.wrapping(left: x, right: y)
  lt: bool = core.i32.lt(left: x, right: y)
  eq: bool = core.i32.eq(left: x, right: y)
  inverse: bool = core.bool.not(value: flag)
  both: bool = core.bool.and(left: flag, right: lt)
  either: bool = core.bool.or(left: eq, right: inverse)
  chosen: bool = core.bool.select(condition: flag, if_true: both, if_false: either)
  out add = add
  out sub = sub
  out mul = mul
  out div = div
  out rem = rem
  out wrap = wrap
  out lt = lt
  out eq = eq
  out chosen = chosen
}
"""
        with tempfile.TemporaryDirectory() as directory:
            executable, module = self.build(source, directory)
            for x, y, flag in [(-100, 7, True), (12345, -17, False), (0, 9, True),
                               (2147483, 1, False), (-2147483, 3, True)]:
                expected = execute_module(module, inputs={"x": x, "y": y, "flag": flag})
                result = self.run_program(executable, x, y, "true" if flag else "false")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), expected)

    def test_output_names_are_emitted_as_safe_json_utf8(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "names",
            "graphs": [{
                "name": "main",
                "nodes": [{
                    "id": "constant",
                    "op": "core.const",
                    "version": 1,
                    "inputs": {},
                    "outputs": {"value": "i32"},
                    "attributes": {"value": 7},
                }],
                "outputs": {'quoted"key': "constant.value", "arabic_قيمة": "constant.value"},
            }],
        }
        with tempfile.TemporaryDirectory() as directory:
            executable, _ = self.build(module, directory)
            result = self.run_program(executable)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {'quoted"key': 7, "arabic_قيمة": 7})


if __name__ == "__main__":
    unittest.main()
