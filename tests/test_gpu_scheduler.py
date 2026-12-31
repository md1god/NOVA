import unittest

from nova.gpu_scheduler import Device, schedule_graph


class GpuSchedulerTests(unittest.TestCase):
    def test_assigns_supported_ops_and_falls_back(self):
        graph = {
            "name": "g",
            "nodes": [
                {"id": "a", "op": "core.i32.add", "inputs": {}, "outputs": {"value": "i32"}},
                {"id": "b", "op": "core.i32.mul", "inputs": {"left": "a.value"}, "outputs": {"value": "i32"}},
            ],
        }
        plan = schedule_graph(graph, [Device("cpu0", "cpu", ()), Device("gpu0", "gpu", ("core.i32.mul",))])
        self.assertEqual(plan["format"], "nova.gpu-schedule/0.1")
        self.assertEqual(plan["assignments"][0]["device"], "cpu0")
        self.assertEqual(plan["assignments"][0]["reason"], "cpu_fallback")
        self.assertEqual(plan["assignments"][1]["device"], "gpu0")
        self.assertEqual(plan["assignments"][1]["reason"], "supported_op")

    def test_requires_cpu_fallback(self):
        graph = {"name": "g", "nodes": []}
        with self.assertRaises(ValueError):
            schedule_graph(graph, [Device("gpu0", "gpu", ("core.i32.add",))])

    def test_deterministic_order(self):
        graph = {"name": "g", "nodes": [
            {"id": "b", "op": "core.i32.add", "inputs": {}, "outputs":{"value":"i32"}},
            {"id": "a", "op": "core.i32.add", "inputs": {}, "outputs":{"value":"i32"}},
        ]}
        plan = schedule_graph(graph, [Device("cpu0","cpu",()), Device("acc1","accelerator",("core.i32.add",))])
        self.assertEqual(plan["order"], ["a","b"])
        self.assertEqual([a["device"] for a in plan["assignments"]], ["acc1","acc1"])


if __name__ == "__main__":
    unittest.main()
