import unittest
from nova.ecs import World
from nova.physics import step_velocity, clamp_position

class PhysicsEcsIntegrationTests(unittest.TestCase):
    def test_step_system_updates_positions_deterministically(self):
        w = World()
        e1 = w.create_entity(); e2 = w.create_entity()
        w.add_component(e1, 'pos', {'x':0.0,'y':0.0})
        w.add_component(e1, 'vel', {'vx':1.0,'vy':2.0})
        w.add_component(e2, 'pos', {'x':5.0,'y':5.0})
        w.add_component(e2, 'vel', {'vx':-1.0,'vy':0.5})
        # system step
        dt = 0.5
        for eid, pos in list(w.query('pos')):
            vel = w.get_component(eid, 'vel')
            nx, ny = step_velocity(pos['x'], pos['y'], vel['vx'], vel['vy'], dt)
            nx, ny = clamp_position(nx, ny, -10.0, -10.0, 10.0, 10.0)
            w.add_component(eid, 'pos', {'x':nx,'y':ny})
        self.assertEqual(w.get_component(e1,'pos'), {'x':0.5,'y':1.0})
        self.assertEqual(w.get_component(e2,'pos'), {'x':4.5,'y':5.25})

    def test_clamp_applied(self):
        x,y = step_velocity(9.9, 0.0, 2.0, 0.0, 1.0)
        x,y = clamp_position(x, y, -10.0, -10.0, 10.0, 10.0)
        self.assertEqual((x,y), (10.0, 0.0))

if __name__ == '__main__':
    unittest.main()
