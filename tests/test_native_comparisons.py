import json, os, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NativeComparisonTests(unittest.TestCase):
    def test_compare_outputs_match(self):
        p = subprocess.run([sys.executable, str(ROOT / 'tools/compare_native.py'), '--json', '--runs', '2'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        r = json.loads(p.stdout)
        self.assertTrue(r['all_output_ok'], r)
        self.assertEqual(r.get('format'), 'nova-native-compare/0.3')
        self.assertEqual(r.get('runs'), 2)
        workloads = {w['workload'] for w in r['workloads']}
        self.assertIn('add', workloads)
        self.assertIn('arith', workloads)
        self.assertIn('mul', workloads)
        for w in r['workloads']:
            names = {x['name'] for x in w['results']}
            self.assertIn('c', names)
            self.assertIn('cpp', names)
            self.assertIn('python', names)
            self.assertIn('nova-native', names)
            rustc = shutil.which('rustc') or (str(Path.home() / '.cargo/bin/rustc') if (Path.home() / '.cargo/bin/rustc').exists() else None)
            if os.environ.get('CI') or rustc:
                self.assertIn('rust', names)
            for item in w['results']:
                timing = item['run'].get('timing', {})
                self.assertGreaterEqual(timing.get('runs', 0), 1)
                self.assertIn('seconds_median', timing)
                self.assertIn('seconds_mean', timing)


if __name__ == '__main__':
    unittest.main()
