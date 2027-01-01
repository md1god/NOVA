import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NativeReportTests(unittest.TestCase):
    def test_report_generated(self):
        tracked = ROOT / 'benchmarks/NATIVE-RESULTS.md'
        before = tracked.read_bytes() if tracked.exists() else None
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'NATIVE-RESULTS.md'
            p = subprocess.run(
                [sys.executable, str(ROOT / 'tools/native_report.py'), '--out', str(out)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            md = out.read_text(encoding='utf-8')
            self.assertIn('all_output_ok: true', md)
            self.assertIn('| nova-native | true |', md)
            # reproducible report structure includes performance and binary-size columns
            self.assertIn('| name | output_ok | run_seconds | artifact_bytes | notes |', md)
            self.assertIn('## Workload: add', md)
            self.assertIn('## Workload: arith', md)
        after = tracked.read_bytes() if tracked.exists() else None
        self.assertEqual(before, after, 'test must not rewrite benchmarks/NATIVE-RESULTS.md')

    def test_default_output_path_is_documented_report(self):
        spec = importlib.util.spec_from_file_location('native_report', ROOT / 'tools/native_report.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.DEFAULT_OUT, ROOT / 'benchmarks/NATIVE-RESULTS.md')


if __name__ == '__main__':
    unittest.main()
