import unittest
from nova.net_sim import DeterministicNetwork

class NetSimTests(unittest.TestCase):
    def test_deterministic_order(self):
        n=DeterministicNetwork()
        n.send(1,'b',{'x':1})
        n.send(1,'a',{'x':2})
        n.send(0,'z',{'x':0})
        msgs=[(m.tick,m.sender,m.payload) for m in n.drain(0)]
        self.assertEqual(msgs, [(0,'z',{'x':0})])
        msgs=[(m.tick,m.sender,m.payload) for m in n.drain(1)]
        self.assertEqual(msgs, [(1,'a',{'x':2}),(1,'b',{'x':1})])
if __name__=='__main__': unittest.main()
