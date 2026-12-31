import unittest

from nova.physics import Aabb, step_velocity


class PhysicsTests(unittest.TestCase):
    def test_aabb_intersection_deterministic(self):
        a = Aabb(0,0,10,10)
        b = Aabb(5,5,10,10)
        c = Aabb(20,20,1,1)
        self.assertTrue(a.intersects(b))
        self.assertFalse(a.intersects(c))

    def test_step_velocity(self):
        self.assertEqual(step_velocity(1,2,3,4,0.5), (2.5, 4.0))
        with self.assertRaises(ValueError):
            step_velocity(0,0,0,0,-1)


    def test_grid_path_navigation_deterministic(self):
        from nova.physics import grid_path
        path = grid_path((0,0),(2,0), {(1,0)}, 3, 2)
        self.assertEqual(path, [(0,0),(0,1),(1,1),(2,1),(2,0)])

if __name__ == '__main__':
    unittest.main()
