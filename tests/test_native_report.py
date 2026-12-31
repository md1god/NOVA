import subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class NativeReportTests(unittest.TestCase):
    def test_report_generated(self):
        p=subprocess.run([sys.executable,str(ROOT/'tools/native_report.py')],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        md=(ROOT/'benchmarks/NATIVE-RESULTS.md').read_text()
        self.assertIn('all_output_ok: true', md)
        self.assertIn('| nova-native | true |', md)
if __name__=='__main__': unittest.main()
