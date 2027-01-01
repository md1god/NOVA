import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class DevtoolsTests(unittest.TestCase):
    def test_formatter(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"m.json"
            p.write_text('{"b":1,"a":2}', encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ROOT/"tools/nova_fmt.py"), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
            self.assertIn('\n  "b": 1,', p.read_text())
    def test_explorer(self):
        proc = subprocess.run([sys.executable, str(ROOT/"tools/nova_test_explorer.py"), "--start","tests","--pattern","test_docs_hygiene.py"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertGreater(obj["count"], 0)

if __name__=='__main__': unittest.main()
