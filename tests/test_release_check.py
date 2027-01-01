import json, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ReleaseCheckTests(unittest.TestCase):
    def test_release_check_runs(self):
        p=subprocess.run([sys.executable,str(ROOT/"tools/nova_release_check.py")],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        obj=json.loads(p.stdout)
        self.assertIn("files",obj)
        self.assertFalse(obj["signed"])
if __name__=='__main__': unittest.main()
