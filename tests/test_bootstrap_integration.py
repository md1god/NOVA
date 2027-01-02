import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class BootstrapIntegrationTests(unittest.TestCase):
    def test_bootstrap_orchestrator_reports_ok(self):
        p = subprocess.run([sys.executable, str(ROOT/'tools/nova_bootstrap.py'), '--json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        report = json.loads(p.stdout)
        self.assertTrue(report['ok'])
        stages = {s['stage']: s for s in report['stages']}
        self.assertTrue(stages['stage1-rust']['ok'])
        self.assertTrue(stages['stage2-nova']['ok'])
        self.assertTrue(stages['stage3-rust-compiler']['ok'])
        self.assertEqual(stages['stage2-nova']['result']['add'], 5)
        for k, v in stages['stage2-nova']['expected'].items():
            self.assertEqual(stages['stage3-rust-compiler']['result'].get(k), v)

if __name__ == '__main__':
    unittest.main()
