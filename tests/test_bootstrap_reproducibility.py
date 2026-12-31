import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class BootstrapReproducibilityTests(unittest.TestCase):
    def test_two_runs_match_normalized(self):
        cmd=[sys.executable, str(ROOT/'tools/nova_bootstrap.py'), '--json']
        a=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        b=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(a.returncode,0,a.stdout+a.stderr)
        self.assertEqual(b.returncode,0,b.stdout+b.stderr)
        ra=json.loads(a.stdout); rb=json.loads(b.stdout)
        for r in (ra,rb):
            for s in r.get('stages',[]):
                s.pop('stdout_tail',None); s.pop('stderr_tail',None)
        self.assertEqual(ra, rb)
if __name__=='__main__': unittest.main()
