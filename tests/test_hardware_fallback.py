import json, subprocess, sys, unittest
from pathlib import Path
from nova.hardware_fallback import select_execution_mode
ROOT=Path(__file__).resolve().parents[1]

class HardwareFallbackTests(unittest.TestCase):
    def test_unmeasured_accel_falls_back(self):
        r=select_execution_mode(accel_available=True, accel_measured=False, deterministic_required=True)
        self.assertEqual(r['mode'],'software-fallback')
        self.assertTrue(r['safe'])

    def test_measured_accel(self):
        r=select_execution_mode(accel_available=True, accel_measured=True, deterministic_required=False)
        self.assertEqual(r['mode'],'accelerated-verified')

    def test_no_accel(self):
        r=select_execution_mode(accel_available=False, accel_measured=False, deterministic_required=True)
        self.assertEqual(r['mode'],'software-fallback')

    def test_deterministic_required_forces_fallback_even_when_measured(self):
        r=select_execution_mode(accel_available=True, accel_measured=True, deterministic_required=True)
        self.assertEqual(r['mode'],'software-fallback')
        self.assertTrue(r['deterministic_required'])
        self.assertTrue(r['safe'])

    def test_cli_e2e(self):
        p=subprocess.run([sys.executable, str(ROOT/'tools/nova_fallback.py'), '--accel-available', '--accel-measured', '--json'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(r['mode'], 'accelerated-verified')

if __name__=='__main__': unittest.main()
