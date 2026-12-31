import unittest
from nova.ecs import World

class EcsSlice2Tests(unittest.TestCase):
    def test_remove_and_destroy(self):
        w=World(); e=w.create_entity(); w.add_component(e,'p',(1,2))
        w.remove_component(e,'p')
        self.assertIsNone(w.get_component(e,'p'))
        w.destroy_entity(e)
        with self.assertRaises(KeyError): w.destroy_entity(e)

if __name__=='__main__': unittest.main()
