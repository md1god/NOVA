import unittest
from nova.ecs import World
from nova.net_sim import DeterministicNetwork
from nova.profiler import Profiler

class GameplayIntegrationTests(unittest.TestCase):
    def test_ecs_network_profiler_flow(self):
        w=World(); p=Profiler(); net=DeterministicNetwork()
        e=w.create_entity(); w.add_component(e,'pos',{'x':0})
        with p.measure('tick'):
            net.send(1,'server',{'eid':e,'dx':1})
            for m in net.drain(1):
                pos=w.get_component(m.payload['eid'],'pos')
                w.add_component(m.payload['eid'],'pos',{'x':pos['x']+m.payload['dx']})
        self.assertEqual(w.get_component(e,'pos')['x'], 1)
        self.assertEqual(p.snapshot()['tick']['count'], 1)
if __name__=='__main__': unittest.main()
