import unittest

from nova.distributed import Worker, plan_graph


class DistributedPlanTests(unittest.TestCase):
    def test_assigns_waves_round_robin(self):
        graph = {"name": "g", "nodes": [
            {"id": "a", "op": "core.i32.add", "inputs": {}, "outputs": {"value":"i32"}},
            {"id": "b", "op": "core.i32.add", "inputs": {}, "outputs": {"value":"i32"}},
            {"id": "c", "op": "core.i32.add", "inputs": {"left":"a.value"}, "outputs": {"value":"i32"}},
        ]}
        plan = plan_graph(graph, [Worker("w2"), Worker("w1")])
        self.assertEqual(plan["format"], "nova.distributed-plan/0.1")
        # workers sorted by name
        self.assertEqual([w["name"] for w in plan["workers"]], ["w1","w2"])
        # first wave has a,b in deterministic order
        self.assertEqual(plan["waves"][0], ["a","b"])
        self.assertEqual([a["worker"] for a in plan["assignments"] if a["wave"]==0], ["w1","w2"])
        self.assertEqual([a["worker"] for a in plan["assignments"] if a["wave"]==1], ["w1"])

    def test_requires_available_worker(self):
        with self.assertRaises(ValueError):
            plan_graph({"name":"g","nodes":[]}, [])


if __name__ == "__main__":
    unittest.main()
