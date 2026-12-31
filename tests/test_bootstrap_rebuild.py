import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class BootstrapRebuildTests(unittest.TestCase):
    def test_rebuild_report_is_stable(self):
        cmd=[sys.executable, str(ROOT/'tools/nova_bootstrap.py'), 'rebuild', '--json']
        p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        r=json.loads(p.stdout)
        self.assertTrue(r['ok'])
        self.assertTrue(r['same_normalized_report'])
        self.assertTrue(r['run1_ok'])
        self.assertTrue(r['run2_ok'])
if __name__=='__main__': unittest.main()
