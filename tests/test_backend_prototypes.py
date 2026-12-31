import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BackendPrototypeProbeTests(unittest.TestCase):
    def test_probe_script_runs_and_reports_structure(self):
        proc = subprocess.run([sys.executable, str(ROOT / 'benchmarks/backend-prototypes/probe_backends.py')],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data['format'], 'nova.backend-probe/0.1')
        self.assertIn('clang', data['tools'])
        self.assertIn('mlir-opt', data['tools'])
        self.assertIn('llvm_clang', data['prototypes'])
        self.assertIn('mlir', data['prototypes'])
        self.assertIn('cranelift', data['prototypes'])
        # each prototype must be honest (ok true/false with reason/artifact)
        for name, p in data['prototypes'].items():
            self.assertIn('ok', p)

    def test_probe_is_deterministic_shape(self):
        # run twice; keys/shape stable (version strings may vary, so compare keys only)
        a = json.loads(subprocess.run([sys.executable, str(ROOT / 'benchmarks/backend-prototypes/probe_backends.py')], capture_output=True, text=True).stdout)
        b = json.loads(subprocess.run([sys.executable, str(ROOT / 'benchmarks/backend-prototypes/probe_backends.py')], capture_output=True, text=True).stdout)
        self.assertEqual(sorted(a.keys()), sorted(b.keys()))
        self.assertEqual(sorted(a['prototypes'].keys()), sorted(b['prototypes'].keys()))


if __name__ == '__main__':
    unittest.main()
