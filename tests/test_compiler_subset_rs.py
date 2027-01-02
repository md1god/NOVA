import json, os, shutil, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARGO = shutil.which("cargo") or (str(Path.home()/".cargo/bin/cargo") if (Path.home()/".cargo/bin/cargo").exists() else None)
MANIFEST = ROOT / "bootstrap" / "compiler_rs" / "Cargo.toml"

class CompilerSubsetRsTests(unittest.TestCase):
    def test_rust_compiler_subset_compiles_bootstrap_nova(self):
        if CARGO is None:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("cargo is required in GitHub Actions; refusing to silently skip Rust tests")
            self.skipTest("cargo not available outside CI")
        # run cargo tests for the compiler crate
        p = subprocess.run([CARGO, "test", "--quiet", "--manifest-path", str(MANIFEST)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + "\n" + p.stderr)
        # compile the bootstrap subset source with the Rust compiler and execute with reference runtime
        src = (ROOT / "bootstrap" / "nova" / "core_subset.nova").read_text(encoding="utf-8")
        p2 = subprocess.run([CARGO, "run", "--quiet", "--manifest-path", str(MANIFEST)], cwd=ROOT, input=src, capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0, p2.stdout + "\n" + p2.stderr)
        module = json.loads(p2.stdout)
        from nova.core import execute_module
        result = execute_module(module)
        expected = {"lit": 7, "add": 5, "sub": 6, "mul": 42, "eq_true": True, "eq_false": False}
        for k, v in expected.items():
            self.assertEqual(result.get(k), v)

if __name__ == "__main__":
    unittest.main()
