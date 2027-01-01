import json, subprocess, sys, tempfile, unittest
from pathlib import Path

from nova.core import validate_module
from nova.receipt import make_receipt
from nova.inspector import explain_receipt

ROOT = Path(__file__).resolve().parents[1]

MOD = {"format":"nova.graph/0.1","module":"m","graphs":[{"name":"main","nodes":[{"id":"c","op":"core.const","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":1}}],"outputs":{"out":"c.value"}}]}


class InspectorTests(unittest.TestCase):
    def test_explain_valid_receipt(self):
        validate_module(MOD)
        r = make_receipt(MOD, graph="main", inputs={})
        rep = explain_receipt(r)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["kind"], "receipt")

    def test_cli_inspects_file(self):
        validate_module(MOD)
        r = make_receipt(MOD, graph="main", inputs={})
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"r.json"
            p.write_text(json.dumps(r), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ROOT/"tools/nova_inspect.py"), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
            out = json.loads(proc.stdout)
            self.assertTrue(out["ok"])
            self.assertEqual(out["kind"], "receipt")


if __name__ == "__main__":
    unittest.main()
