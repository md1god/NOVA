import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from nova import native
from nova.backends.codegen import emit_c_for_program
from nova.errors import NovaError
from nova.text import parse_text

ROOT = Path(__file__).resolve().parents[1]
CC = native.compiler_path()
READELF = shutil.which("readelf")
NM = shutil.which("nm")

SAMPLE_SOURCE = """graph main {
  a: i32 = const 40
  b: i32 = const 2
  sum: i32 = core.i32.add.checked(left: a, right: b)
  out result = sum
}
"""


def sample_module():
    return parse_text(SAMPLE_SOURCE)


def run_program(executable):
    return subprocess.run(
        [str(executable)], capture_output=True, text=True, check=False, timeout=10,
    )


def section_names(executable):
    result = subprocess.run(
        [READELF, "-S", str(executable)], capture_output=True, text=True, check=False, timeout=10,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return result.stdout


class NativeCodegenTests(unittest.TestCase):
    def test_emit_c_for_example(self):
        module = json.loads((ROOT / 'examples/add.json').read_text(encoding='utf-8'))
        r = emit_c_for_program(module, graph='main')
        self.assertEqual(r.backend, 'c-reference')
        self.assertIn('int main', r.source)
        self.assertEqual(r.graph, 'main')
        self.assertEqual(r.source_map['format'], 'nova.native-source-map/0.1')
        self.assertTrue({'left', 'right', 'sum'} <= {
            m['source_node'] for m in r.source_map['mappings']
        })

    def test_emit_c_includes_source_markers_and_structured_map(self):
        module = sample_module()
        result = emit_c_for_program(module, graph='main')
        source_map = result.source_map
        self.assertEqual(source_map['format'], 'nova.native-source-map/0.1')
        self.assertEqual(source_map['graph'], 'main')
        self.assertEqual(source_map['backend'], 'c-reference')
        self.assertEqual(source_map['generated'], 'module.c')
        c_lines = result.source.splitlines()
        self.assertEqual(source_map['c_source_lines'], len(c_lines))

        by_node = {m['source_node']: m for m in source_map['mappings']}
        self.assertEqual(set(by_node), {'a', 'b', 'sum'})
        expected_symbols = {'a': 'n0', 'b': 'n1', 'sum': 'n2'}
        for nid, symbol in expected_symbols.items():
            mapping = by_node[nid]
            self.assertEqual(mapping['c_symbol'], symbol)
            self.assertTrue(mapping['c_line_numbers'], nid)
            self.assertGreaterEqual(mapping['c_start_line'], 1)
            self.assertLessEqual(mapping['c_end_line'], len(c_lines))
            self.assertIn(mapping['c_start_line'], mapping['c_line_numbers'])
            self.assertIn(mapping['c_end_line'], mapping['c_line_numbers'])
            self.assertIn(f'/* nova-node: {nid} op=', c_lines[mapping['c_start_line'] - 1])
            block_lines = [c_lines[number - 1] for number in mapping['c_line_numbers']]
            self.assertIn(symbol, '\n'.join(block_lines), nid)
            for line_number in mapping['c_line_numbers']:
                self.assertGreaterEqual(line_number, mapping['c_start_line'])
                self.assertLessEqual(line_number, mapping['c_end_line'])
            self.assertEqual(mapping['c_line_numbers'],
                             list(range(mapping['c_start_line'], mapping['c_end_line'] + 1)))
        markers = re.findall(
            r"/\* nova-node: (\S+) op=(\S+) symbol=(n\d+) \*/", result.source
        )
        self.assertEqual(markers, [
            ('a', 'core.const', 'n0'),
            ('b', 'core.const', 'n1'),
            ('sum', 'core.i32.add.checked', 'n2'),
        ])
        self.assertEqual(native.build_source_map(module, 'main'), source_map)


@unittest.skipUnless(CC, "a host C compiler (cc/clang/gcc) is not installed")
class NativeDebugSourceMapTests(unittest.TestCase):
    def test_debug_symbols_are_opt_in_and_present(self):
        if READELF is None:
            self.skipTest("readelf is not installed")
        module = sample_module()
        with tempfile.TemporaryDirectory() as directory:
            debug_exe = Path(directory) / "debug-program"
            plain_exe = Path(directory) / "plain-program"
            debug_build = native.build_executable(module, debug_exe, debug=True)
            plain_build = native.build_executable(module, plain_exe)
            self.assertTrue(debug_build.debug)
            self.assertFalse(plain_build.debug)
            self.assertEqual(json.loads(run_program(debug_exe).stdout), {"result": 42})
            self.assertEqual(json.loads(run_program(plain_exe).stdout), {"result": 42})
            debug_sections = section_names(debug_exe)
            plain_sections = section_names(plain_exe)
            self.assertIn(".debug_info", debug_sections)
            self.assertIn(".debug_line", debug_sections)
            self.assertNotIn(".debug_info", plain_sections)
            decoded = subprocess.run(
                [READELF, "--debug-dump=decodedline", str(debug_exe)],
                capture_output=True, text=True, check=False, timeout=10,
            )
            self.assertEqual(decoded.returncode, 0, decoded.stderr)
            self.assertIn("module.c", decoded.stdout)

    def test_cli_writes_source_map_and_builds_debug_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            td = Path(directory)
            mod = td / "sample.nova"
            mod.write_text(SAMPLE_SOURCE, encoding="utf-8")
            out = td / "program"
            map_path = td / "program.map.json"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_build.py"), str(mod),
                 "-o", str(out), "--debug", "--source-map", str(map_path),
                 "--link-flag=-lm", "--force"],
                capture_output=True, text=True, env=env, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads(proc.stdout.strip())
            self.assertTrue(meta["ok"])
            self.assertEqual(meta["kind"], "executable")
            self.assertEqual(meta["graph"], "main")
            self.assertTrue(meta["debug"])
            self.assertEqual(meta["link_flags"], ["-lm"])
            self.assertEqual(meta["source_map"], str(map_path))
            self.assertTrue(out.exists())
            program = run_program(out)
            self.assertEqual(program.returncode, 0, program.stderr)
            self.assertEqual(json.loads(program.stdout), {"result": 42})
            source_map = json.loads(map_path.read_text(encoding="utf-8"))
            self.assertEqual(source_map["format"], "nova.native-source-map/0.1")
            by_node = {m["source_node"]: m for m in source_map["mappings"]}
            self.assertEqual(set(by_node), {"a", "b", "sum"})
            for mapping in source_map["mappings"]:
                self.assertTrue(mapping["c_line_numbers"])
                self.assertLessEqual(max(mapping["c_line_numbers"]), source_map["c_source_lines"])
            if READELF is not None:
                self.assertIn(".debug_info", section_names(out))

    def test_cli_emit_object_and_module_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            td = Path(directory)
            mod = td / "sample.nova"
            mod.write_text(SAMPLE_SOURCE, encoding="utf-8")
            obj = td / "sample.o"
            map_path = td / "sample.map.json"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_build.py"), str(mod),
                 "-o", str(obj), "--emit-object", "--debug", "--source-map", str(map_path)],
                capture_output=True, text=True, env=env, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads(proc.stdout.strip())
            self.assertEqual(meta["kind"], "object")
            self.assertTrue(meta["debug"])
            self.assertTrue(obj.exists())
            obj.chmod(0o600)
            self.assertTrue(map_path.exists())
            self.assertEqual(json.loads(map_path.read_text(encoding="utf-8")),
                             native.build_source_map(sample_module(), "main"))
            linked = native.link_objects([obj], td / "linked")
            program = run_program(linked.executable)
            self.assertEqual(program.returncode, 0, program.stderr)
            self.assertEqual(json.loads(program.stdout), {"result": 42})

            exe = td / "module-cli-program"
            map2 = td / "module-cli.map.json"
            env_mod = os.environ.copy()
            env_mod["PYTHONPATH"] = str(ROOT / "src")
            proc2 = subprocess.run(
                [sys.executable, "-m", "nova.native", str(mod), "-o", str(exe),
                 "--debug", "--source-map", str(map2), "--force"],
                capture_output=True, text=True, env=env_mod, timeout=60,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
            self.assertTrue(exe.exists())
            self.assertTrue(map2.exists())
            self.assertEqual(json.loads(run_program(exe).stdout), {"result": 42})
            self.assertEqual(json.loads(map2.read_text(encoding="utf-8"))["graph"], "main")


@unittest.skipUnless(CC, "a host C compiler (cc/clang/gcc) is not installed")
class NativeLinkerIntegrationTests(unittest.TestCase):
    def test_compile_object_and_link_objects(self):
        module = sample_module()
        with tempfile.TemporaryDirectory() as directory:
            td = Path(directory)
            obj_path = td / "main.o"
            obj = native.compile_object(module, obj_path, debug=True)
            obj_path.chmod(0o600)
            self.assertEqual(obj.path, obj_path)
            self.assertEqual(obj.graph, "main")
            self.assertTrue(obj.debug)
            self.assertGreater(obj.source_bytes, 0)
            self.assertEqual(obj.source_map["format"], "nova.native-source-map/0.1")
            self.assertTrue(obj_path.exists())
            with self.assertRaisesRegex(NovaError, "pass --force"):
                native.compile_object(module, obj_path)
            native.compile_object(module, obj_path, force=True)
            obj_path.chmod(0o600)

            linked = native.link_objects([obj_path], td / "linked", link_flags=("-lm",))
            self.assertEqual(linked.executable, td / "linked")
            self.assertEqual(linked.objects, (obj_path,))
            self.assertEqual(linked.link_flags, ("-lm",))
            program = run_program(linked.executable)
            self.assertEqual(program.returncode, 0, program.stderr)
            self.assertEqual(json.loads(program.stdout), {"result": 42})

            with self.assertRaisesRegex(NovaError, "at least one object"):
                native.link_objects([], td / "empty")
            with self.assertRaisesRegex(NovaError, "does not exist"):
                native.link_objects([td / "missing.o"], td / "missing")

    def test_build_executable_links_extra_objects_and_validates_flags(self):
        if NM is None:
            self.skipTest("nm is not installed")
        module = sample_module()
        with tempfile.TemporaryDirectory() as directory:
            td = Path(directory)
            extra_c = td / "extra.c"
            extra_c.write_text("int nova_u4_3_marker(void) { return 42; }\n", encoding="utf-8")
            extra_o = td / "extra.o"
            compiled = subprocess.run(
                [CC, "-std=c11", "-c", str(extra_c), "-o", str(extra_o)],
                capture_output=True, text=True, check=False, timeout=30,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            extra_o.chmod(0o600)
            exe = td / "with-extra"
            build = native.build_executable(
                module, exe, link_flags=("-lm",), extra_objects=(extra_o,),
            )
            self.assertEqual(build.link_flags, ("-lm",))
            self.assertFalse(build.debug)
            program = run_program(exe)
            self.assertEqual(program.returncode, 0, program.stderr)
            self.assertEqual(json.loads(program.stdout), {"result": 42})
            symbols = subprocess.run(
                [NM, str(exe)], capture_output=True, text=True, check=False, timeout=10,
            )
            self.assertEqual(symbols.returncode, 0, symbols.stderr)
            self.assertIn("nova_u4_3_marker", symbols.stdout)

            self.assertEqual(
                native.validate_link_flags(["-lm", "-pthread", "-Wl,--as-needed", "-Wl,-z,relro"]),
                ("-lm", "-pthread", "-Wl,--as-needed", "-Wl,-z,relro"),
            )
            for unsafe_path_flag in ("-L/tmp", "-Wl,-rpath,/tmp", "-Wl,-rpath,$ORIGIN"):
                with self.subTest(unsafe_path_flag=unsafe_path_flag), self.assertRaises(NovaError):
                    native.validate_link_flags([unsafe_path_flag])
            for bad in (
                "-lm", None, [123], [""], ["-o"], ["-o", "evil"], ["-c"], ["--shared"],
                ["-lm -O2"], ["-lm\n"], ["-Wl,"], ["-L"], ["--"], ["@response"],
                ["-Wl,-o,evil"], ["-l"], ["-Lbad path"],
                ["-Wl,--output=evil"], ["-Wl,--outp=evil"], ["-Wl,--Map=m"], ["-Wl,-dT,x"],
                ["-Wl,--dependency-file=d"], ["-Wl,--default-script=s"], ["-Wl,-rpath"],
                ["-Wl,-rpath,-o"], ["-Wl,--unknown-option"],
            ):
                with self.subTest(bad=bad):
                    with self.assertRaises(NovaError):
                        native.validate_link_flags(bad)
            for bad in (["-o", "x"], ["-c"], ["-lm\n"], ["-Wl,"], ["--shared"]):
                with self.subTest(flag=bad):
                    target = td / "rejected"
                    with self.assertRaises(NovaError):
                        native.build_executable(module, target, link_flags=bad)
                    self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
