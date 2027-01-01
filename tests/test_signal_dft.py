import math, time, unittest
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

    def test_several_lengths_roundtrip(self):
        for n in (1, 2, 3, 5, 8, 16):
            orig = [math.sin(2*math.pi*k/n) for k in range(n)]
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

    def test_empty_rejected(self):
        with self.assertRaises(Exception):
            dft([])

    def test_bool_rejected(self):
        with self.assertRaises(Exception):
            dft([True, False])

    def test_nan_rejected(self):
        with self.assertRaises(Exception):
            dft([float("nan")])

    def test_inf_rejected(self):
        with self.assertRaises(Exception):
            dft([float("inf")])

    def test_idft_wrong_pair_shape_rejected(self):
        with self.assertRaises(Exception):
            idft([(1.0, 2.0, 3.0)])  # wrong shape
        with self.assertRaises(Exception):
            idft([1.0, 2.0])  # not pairs
        with self.assertRaises(Exception):
            idft([])

    def test_idft_bool_nan_inf_rejected(self):
        with self.assertRaises(Exception):
            idft([(True, 0.0)])
        with self.assertRaises(Exception):
            idft([(float('nan'), 0.0)])
        with self.assertRaises(Exception):
            idft([(0.0, float('inf'))])

    def test_complex_python_type_rejected(self):
        # Python complex is not an accepted f64 input
        with self.assertRaises(Exception):
            dft([1+2j, 0])

    def test_size_limit_4096(self):
        # 4096 is the max allowed; should run (just measure)
        samples = [float(i % 7) for i in range(4096)]
        t0 = time.perf_counter()
        spec = dft(samples)
        dt = time.perf_counter() - t0
        self.assertEqual(len(spec), 4096)
        # sanity: DC component is sum
        self.assertAlmostEqual(spec[0][0], sum(samples), places=6)
        # report timing (printed for evidence)
        print(f"DFT_4096_SECONDS={dt:.3f}")

if __name__ == "__main__":
    unittest.main()
