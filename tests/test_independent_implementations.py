import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class IndependentImplementationSliceTests(unittest.TestCase):
    def test_cpp_subset_runs(self):
        src = ROOT / 'implementations/cpp/nova_core_subset.cpp'
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / 'nova_cpp_subset'
            subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-pedantic','-o',str(exe),str(src)], check=True, cwd=ROOT)
            out = subprocess.run([str(exe)], check=True, capture_output=True, text=True, cwd=ROOT)
            self.assertIn('NOVA_CPP_SUBSET_OK', out.stdout)
            for op in ['PASS lit=7','PASS add=5','PASS sub=6','PASS mul=42','PASS eq=1','PASS eq=0']:
                self.assertIn(op, out.stdout)

    def test_rust_subset_compiles_and_runs(self):
        src = ROOT / 'implementations/rust/nova_core_subset.rs'
        rustc = shutil.which('rustc') or (str(Path.home()/'.cargo/bin/rustc') if (Path.home()/'.cargo/bin/rustc').exists() else None)
        if rustc is None:
            if os.environ.get('GITHUB_ACTIONS') == 'true':
                self.fail('rustc is required in GitHub Actions; refusing to silently skip Rust compilation')
            self.skipTest('rustc not available outside CI')
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / 'nova_rust_subset'
            subprocess.run([rustc,'-O',str(src),'-o',str(exe)], check=True, cwd=ROOT)
            out = subprocess.run([str(exe)], check=True, capture_output=True, text=True, cwd=ROOT)
            self.assertIn('NOVA_RUST_SUBSET_OK', out.stdout)
            for op in ['PASS lit=7','PASS add=5','PASS sub=6','PASS mul=42','PASS eq=1','PASS eq=0']:
                self.assertIn(op, out.stdout)


if __name__ == '__main__':
    unittest.main()
