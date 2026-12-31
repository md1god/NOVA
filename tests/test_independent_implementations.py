import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class IndependentImplementationSliceTests(unittest.TestCase):
    def test_cpp_subset_runs(self):
        src = ROOT / 'implementations/cpp/nova_core_subset.cpp'
        exe = ROOT / '.tmp/nova_cpp_subset'
        exe.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-pedantic','-o',str(exe),str(src)], check=True, cwd=ROOT)
        out = subprocess.run([str(exe)], check=True, capture_output=True, text=True, cwd=ROOT)
        self.assertIn('NOVA_CPP_SUBSET_OK', out.stdout)
        for op in ['PASS lit=7','PASS add=5','PASS sub=6','PASS mul=42','PASS eq=1','PASS eq=0']:
            self.assertIn(op, out.stdout)

    def test_rust_source_mirrors_case_set(self):
        rust = (ROOT / 'implementations/rust/nova_core_subset.rs').read_text()
        for token in ['op:"lit"', 'op:"add"', 'op:"sub"', 'op:"mul"', 'op:"eq"', 'NOVA_RUST_SUBSET_OK']:
            self.assertIn(token, rust)


if __name__ == '__main__':
    unittest.main()
