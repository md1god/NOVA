import unittest

from nova.ecs import World
from nova.multiplayer import MessageQueue


class EcsMultiplayerTests(unittest.TestCase):
    def test_ecs_deterministic(self):
        w = World()
        e = w.create_entity()
        w.add_component(e, 'pos', (1,2))
        self.assertEqual(w.query('pos'), [(e, (1,2))])

    def test_message_queue(self):
        q = MessageQueue()
        q.enqueue('p1', {'move': 1})
        msgs = q.step()
        self.assertEqual(msgs[0]['sender'], 'p1')
        self.assertEqual(q.tick, 1)


if __name__ == '__main__':
    unittest.main()
