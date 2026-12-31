import unittest
from nova.physics import clamp_position, Aabb

class PhysicsSlice2Tests(unittest.TestCase):
    def test_clamp_position(self):
        self.assertEqual(clamp_position(5,-1,0,0,2,2), (2.0,0.0))
    def test_bad_bounds(self):
        with self.assertRaises(ValueError): clamp_position(0,0,2,0,1,1)

if __name__ == '__main__':
    unittest.main()
