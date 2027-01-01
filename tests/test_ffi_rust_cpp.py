import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nova.ffi.cpp import CppBinding, NOVA_ABI_CPP_BINDINGS, validated_abi_bindings as validated_cpp_bindings
from nova.ffi.rust import RustBinding, NOVA_ABI_RUST_BINDINGS, validated_abi_bindings as validated_rust_bindings


def _cargo():
    found = shutil.which("cargo")
    if found:
        return found
    home = Path.home() / ".cargo" / "bin" / "cargo"
    if home.exists():
        return str(home)
    return None


def _cxx():
    return shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")


class RustCppBindingsTests(unittest.TestCase):
    def test_python_descriptor_contracts_match_real_bindings(self):
        rust = validated_rust_bindings()
        cpp = validated_cpp_bindings()
        self.assertEqual([b.symbol for b in rust], [b.symbol for b in NOVA_ABI_RUST_BINDINGS])
        self.assertEqual([b.symbol for b in cpp], [b.symbol for b in NOVA_ABI_CPP_BINDINGS])
        self.assertTrue(all(b.error_mode == "result" for b in rust))
        self.assertTrue(all(b.ownership == "borrowed" for b in rust))
        self.assertTrue(all(b.error_mode in ("no-throw", "status-code") for b in cpp))
        self.assertTrue(all(b.ownership == "caller-owns" for b in cpp))
        # Existing descriptor shapes remain valid.
        RustBinding(symbol="nova_add", signature="a:i32,b:i32)->i32", ownership="borrowed", error_mode="result").validate()
        CppBinding(symbol="nova_add", signature="int nova_add(int a,int b)", ownership="caller-owns", error_mode="no-throw").validate()

    def test_rust_binding_builds_and_tests_against_c_abi(self):
        cargo = _cargo()
        self.assertIsNotNone(cargo, "cargo is required for U6-2 Rust binding tests")
        env = os.environ.copy()
        cargo_bin = str(Path(cargo).parent)
        env["PATH"] = cargo_bin + os.pathsep + env.get("PATH", "")
        env.setdefault("CARGO_NET_OFFLINE", "true")
        import shutil as _shutil, tempfile
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # Copy crate + C ABI into temp to avoid dirtying the repo (target/lock).
            (tmp / "native").mkdir()
            _shutil.copytree(ROOT / "native" / "rust", tmp / "native" / "rust")
            _shutil.copytree(ROOT / "native" / "c", tmp / "native" / "c")
            env["CARGO_TARGET_DIR"] = str(tmp / "target")
            r = subprocess.run(
                [cargo, "test", "--offline", "--manifest-path", str(tmp / "native" / "rust" / "Cargo.toml")],
                cwd=tmp,
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            self.assertEqual(r.returncode, 0, r.stdout + "\n" + r.stderr)

    def test_cpp_binding_compiles_and_runs_with_ownership_and_error_contracts(self):
        cxx = _cxx()
        self.assertIsNotNone(cxx, "C++ compiler is required for U6-2 C++ binding tests")
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "binding_smoke"
            compile_cmd = [
                cxx,
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-I",
                str(ROOT / "native" / "c"),
                str(ROOT / "native" / "cpp" / "binding_smoke.cpp"),
                str(ROOT / "native" / "c" / "nova_abi.c"),
                "-o",
                str(exe),
            ]
            c = subprocess.run(compile_cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertEqual(c.returncode, 0, c.stdout + "\n" + c.stderr)
            run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stdout + "\n" + run.stderr)
            self.assertIn('"ok":true', run.stdout)
            self.assertIn('"abi_version":1', run.stdout)


if __name__ == "__main__":
    unittest.main()
