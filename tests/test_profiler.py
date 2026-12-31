import unittest
from nova.profiler import Profiler

class ProfilerTests(unittest.TestCase):
    def test_record_and_snapshot(self):
        p=Profiler()
        p.record('step', 0.1)
        p.record('step', 0.2)
        s=p.snapshot()
        self.assertEqual(s['step']['count'], 2)
        self.assertAlmostEqual(s['step']['total_s'], 0.3)
    def test_measure(self):
        p=Profiler()
        with p.measure('work'):
            x=sum(range(1000))
        self.assertEqual(p.snapshot()['work']['count'], 1)
        self.assertGreaterEqual(p.snapshot()['work']['total_s'], 0.0)
if __name__=='__main__': unittest.main()
