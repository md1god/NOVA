import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from nova.ffi.codegen import (
    FnSig, abi_layout, c_header, generate_bindings, validate_abi_compatibility,
)


ROOT = Path(__file__).resolve().parents[1]
SPEC = {
    "format": "nova.ffi-spec/0.1",
    "abi": {
        "name": "nova_c",
        "version": 1,
        "calling_convention": "cdecl",
        "endianness": "little",
        "pointer_size": 8,
    },
    "structs": [
        {"name": "Pair", "fields": [
            {"name": "tag", "type": "u8"},
            {"name": "value", "type": "i32"},
            {"name": "weight", "type": "f64"},
        ]}
    ],
    "functions": [
        {"name": "add", "return": "i32", "args": [
            {"name": "left", "type": "i32"}, {"name": "right", "type": "i32"}
        ]},
        {"name": "reset", "return": "void", "args": []},
    ],
}


class FfiCodegenTests(unittest.TestCase):
    def test_legacy_header_api(self):
        self.assertEqual(
            c_header(FnSig("add", "i32", (("a", "i32"), ("b", "i32")))),
            "int32_t add(int32_t a, int32_t b);",
        )
        with self.assertRaisesRegex(ValueError, "reserved"):
            c_header(FnSig("int", "i32", ()))

    def test_layout_padding_and_abi_compatibility(self):
        layout = abi_layout(SPEC)
        pair = layout["structs"]["Pair"]
        self.assertEqual([f["offset"] for f in pair["fields"]], [0, 4, 8])
        self.assertEqual(pair["size"], 16)
        validate_abi_compatibility(SPEC, layout)
        altered = json.loads(json.dumps(layout))
        altered["structs"]["Pair"]["fields"][1]["offset"] = 1
        with self.assertRaisesRegex(ValueError, "ABI incompatibility"):
            validate_abi_compatibility(SPEC, altered)

    def test_generated_artifacts_and_ctypes_layout(self):
        outputs = generate_bindings(SPEC)
        self.assertEqual(set(outputs), {
            "nova_ffi.h", "nova_ffi.py", "nova_ffi.d.ts", "nova_ffi.abi.json"
        })
        self.assertIn("_Static_assert(sizeof(Pair) == 16", outputs["nova_ffi.h"])
        self.assertIn("export function add(left: number, right: number): number;", outputs["nova_ffi.d.ts"])
        namespace = {}
        exec(compile(outputs["nova_ffi.py"], "nova_ffi.py", "exec"), namespace)
        Pair = namespace["Pair"]
        import ctypes
        self.assertEqual(ctypes.sizeof(Pair), 16)
        self.assertEqual(Pair.value.offset, 4)
        self.assertEqual(Pair.weight.offset, 8)

    def test_c_compiler_layout_matches_manifest(self):
        compiler = shutil.which("cc") or shutil.which("clang")
        self.assertIsNotNone(compiler, "CI runner must provide a C11 compiler for ABI verification")
        with tempfile.TemporaryDirectory() as temp:
            output_dir = Path(temp)
            (output_dir / "nova_ffi.h").write_text(
                generate_bindings(SPEC)["nova_ffi.h"], encoding="utf-8"
            )
            source = output_dir / "probe.c"
            source.write_text(
                '#include "nova_ffi.h"\n'
                '#include <stdio.h>\n'
                'int main(void) {\n'
                '  printf("{\\\"size\\\":%zu,\\\"alignment\\\":%zu,'
                '\\\"tag\\\":%zu,\\\"value\\\":%zu,\\\"weight\\\":%zu}",\n'
                '    sizeof(Pair), _Alignof(Pair), offsetof(Pair, tag), '
                'offsetof(Pair, value), offsetof(Pair, weight));\n'
                '  return 0;\n'
                '}\n',
                encoding="utf-8",
            )
            binary = output_dir / "abi-probe"
            built = subprocess.run(
                [compiler, "-std=c11", "-Wall", "-Werror", "-I", str(output_dir),
                 str(source), "-o", str(binary)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run(
                [str(binary)], text=True, capture_output=True, check=False,
            )
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            observed = json.loads(ran.stdout)
            expected = abi_layout(SPEC)["structs"]["Pair"]
            self.assertEqual(observed, {
                "size": expected["size"],
                "alignment": expected["alignment"],
                "tag": expected["fields"][0]["offset"],
                "value": expected["fields"][1]["offset"],
                "weight": expected["fields"][2]["offset"],
            })

    def test_rejects_unknown_and_duplicate_abi_fields(self):
        invalid = json.loads(json.dumps(SPEC))
        invalid["structs"][0]["fields"][0]["type"] = "long-double"
        with self.assertRaisesRegex(ValueError, "unsupported ABI type"):
            generate_bindings(invalid)
        invalid = json.loads(json.dumps(SPEC))
        invalid["structs"][0]["fields"].append({"name": "tag", "type": "u8"})
        with self.assertRaisesRegex(ValueError, "duplicate field"):
            generate_bindings(invalid)

    def test_cli_end_to_end_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            spec_path = root / "spec.json"
            out_dir = root / "out"
            spec_path.write_text(json.dumps(SPEC), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_ffi.py"),
                 str(spec_path), "--out-dir", str(out_dir)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue((out_dir / "nova_ffi.h").is_file())
            self.assertTrue((out_dir / "nova_ffi.py").is_file())
            self.assertTrue((out_dir / "nova_ffi.d.ts").is_file())
            self.assertTrue((out_dir / "nova_ffi.abi.json").is_file())
            bad_spec = root / "bad.json"
            bad_spec.write_text('{"format":"wrong"}', encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "nova_ffi.py"),
                 str(bad_spec), "--out-dir", str(root / "bad-out")],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("format must be", bad.stderr)


if __name__ == "__main__":
    unittest.main()
