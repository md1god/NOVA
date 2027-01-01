import unittest
from nova.distributed import run_local_workers

MOD = {
    "format": "nova.graph/0.1",
    "module": "m",
    "graphs": [{
        "name": "main",
        "nodes": [
            {"id": "c1", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 2}},
            {"id": "c2", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 40}},
            {"id": "s", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "c1.value", "right": "c2.value"}, "outputs": {"value": "i32"}},
        ],
        "outputs": {"sum": "s.value"}
    }]
}

class DistributedTests(unittest.TestCase):
    def test_local_workers(self):
        res = run_local_workers(MOD, "main", [{}, {}], max_workers=2)
        self.assertEqual([r.outputs["sum"] for r in res], [42, 42])
        self.assertEqual(res[0].worker, "local-0")

if __name__ == "__main__":
    unittest.main()
