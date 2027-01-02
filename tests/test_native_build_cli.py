import json, os, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class NativeBuildCliTests(unittest.TestCase):
    def test_build_and_run_example(self):
        out = ROOT / ".tmp" / "nova_build_cli_test_out"
        out.parent.mkdir(exist_ok=True)
        if out.exists(): out.unlink()
        cmd = [sys.executable, str(ROOT/'tools/nova_build.py'), str(ROOT/'examples/add.json'), '-o', str(out), '--force']
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(ROOT/'src')})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        meta = json.loads(p.stdout.strip())
        self.assertTrue(meta['ok'])
        self.assertEqual(meta['graph'], 'main')
        self.assertTrue(out.exists())
        r = subprocess.run([str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # add.json produces answer=42
        self.assertIn('42', r.stdout)

if __name__ == '__main__':
    unittest.main()
