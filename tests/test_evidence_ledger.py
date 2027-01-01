import json, subprocess, sys, tempfile, unittest
from pathlib import Path
from nova.evidence_ledger import EvidenceEntry, build_ledger, load_ledger
ROOT = Path(__file__).resolve().parents[1]

class EvidenceLedgerTests(unittest.TestCase):
    def test_build_and_separate(self):
        ledger = build_ledger([
            EvidenceEntry("r1","receipt","r.json","0"*64,"claim"),
            EvidenceEntry("p1","proof","p.json","1"*64,"claim"),
        ], name="demo")
        self.assertEqual(ledger["summary"]["total"], 2)
        self.assertEqual(ledger["separation"]["receipts"], ["r1"])
        self.assertEqual(ledger["separation"]["proofs"], ["p1"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"a.json"
            p.write_text("{}", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ROOT/"tools/nova_ledger.py"), "--name","demo","--add",f"receipt:{p}:ok"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
            obj = json.loads(proc.stdout)
            self.assertEqual(obj["format"], "nova.evidence-ledger/0.1")
            self.assertEqual(obj["entries"][0]["kind"], "receipt")

if __name__=='__main__': unittest.main()
