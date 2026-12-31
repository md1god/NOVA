import unittest
from nova.hardware_fallback import select_execution_mode

class HardwareFallbackTests(unittest.TestCase):
    def test_unmeasured_accel_falls_back(self):
        r=select_execution_mode(accel_available=True, accel_measured=False, deterministic_required=True)
        self.assertEqual(r['mode'],'software-fallback')
    def test_measured_accel(self):
        r=select_execution_mode(accel_available=True, accel_measured=True, deterministic_required=False)
        self.assertEqual(r['mode'],'accelerated-verified')
    def test_no_accel(self):
        r=select_execution_mode(accel_available=False, accel_measured=False, deterministic_required=True)
        self.assertEqual(r['mode'],'software-fallback')
if __name__=='__main__': unittest.main()
