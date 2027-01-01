import unittest
from nova.signal import dft, idft

class SignalDftTests(unittest.TestCase):
    def test_impulse_dft(self):
        spec = dft([1,0,0,0])
        self.assertEqual(spec, ((1.0,0.0),(1.0,0.0),(1.0,0.0),(1.0,0.0)))

    def test_roundtrip_real_signal(self):
        orig = [1.0, 2.0, 3.0, 4.0]
        back = idft(dft(orig))
        for (got_r, got_i), expected in zip(back, orig):
            self.assertAlmostEqual(got_r, expected, places=9)
            self.assertAlmostEqual(got_i, 0.0, places=9)

    def test_dc_signal(self):
        spec = dft([3,3,3,3])
        self.assertAlmostEqual(spec[0][0], 12.0, places=9)
        for r,i in spec[1:]:
            self.assertAlmostEqual(r, 0.0, places=9)
            self.assertAlmostEqual(i, 0.0, places=9)

    def test_bounds_rejected(self):
        with self.assertRaises(Exception):
            dft([0.0] * 5000)

if __name__ == "__main__":
    unittest.main()
