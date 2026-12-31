import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BootstrapStage1Tests(unittest.TestCase):
    def test_rust_subset_project_tests_pass(self):
        cargo = shutil.which('cargo') or (str(Path.home()/'.cargo/bin/cargo') if (Path.home()/'.cargo/bin/cargo').exists() else None)
        if cargo is None:
            self.skipTest('cargo not available')
        manifest = ROOT / 'bootstrap/rust/Cargo.toml'
        self.assertTrue(manifest.exists())
        p = subprocess.run([cargo,'test','--quiet','--manifest-path',str(manifest)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == '__main__':
    unittest.main()
