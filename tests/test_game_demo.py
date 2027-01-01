import unittest
from nova.game_demo import step_paddle
class GameDemoTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(step_paddle(10,5),15)
        self.assertEqual(step_paddle(0,-5),0)
        self.assertEqual(step_paddle(90,20,width=20,max_x=100),80)
if __name__=='__main__': unittest.main()
