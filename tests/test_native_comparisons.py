import json, os, shutil, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class NativeComparisonTests(unittest.TestCase):
    def test_compare_outputs_match(self):
        p=subprocess.run([sys.executable, str(ROOT/'tools/compare_native.py'), '--json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
        r=json.loads(p.stdout)
        self.assertTrue(r['all_output_ok'], r)
        workloads={w['workload'] for w in r['workloads']}
        self.assertIn('add', workloads)
        self.assertIn('arith', workloads)
        self.assertIn('mul', workloads)
        for w in r['workloads']:
            names={x['name'] for x in w['results']}
            self.assertIn('c', names)
            self.assertIn('python', names)
            self.assertIn('nova-native', names)
            rustc = shutil.which('rustc') or (str(Path.home()/'.cargo/bin/rustc') if (Path.home()/'.cargo/bin/rustc').exists() else None)
            if os.environ.get('CI') or rustc:
                self.assertIn('rust', names)

if __name__=='__main__': unittest.main()
