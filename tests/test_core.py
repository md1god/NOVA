import unittest

from nova.core import NovaError, execute_module, validate_module


def sample_module():
    return {
        "format": "nova.graph/0.1",
        "module": "test_add",
        "graphs": [{
            "name": "main",
            "nodes": [
                {"id": "a", "op": "core.const", "version": 1,
                 "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 19}},
                {"id": "b", "op": "core.const", "version": 1,
                 "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 23}},
                {"id": "sum", "op": "core.i32.add.checked", "version": 1,
                 "inputs": {"left": "a.value", "right": "b.value"},
                 "outputs": {"value": "i32"}, "attributes": {}}
            ],
            "outputs": {"answer": "sum.value"}
        }]
    }


class NovaCoreTests(unittest.TestCase):
    def test_addition(self):
        self.assertEqual(execute_module(sample_module()), {"answer": 42})

    def test_topological_order_is_independent_of_source_order(self):
        module = sample_module()
        module["graphs"][0]["nodes"].reverse()
        self.assertEqual(execute_module(module), {"answer": 42})

    def test_unknown_operation_is_rejected(self):
        module = sample_module()
        module["graphs"][0]["nodes"][0]["op"] = "custom.magic"
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_type_mismatch_is_rejected(self):
        module = sample_module()
        module["graphs"][0]["nodes"][1]["outputs"]["value"] = "bool"
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_cycle_is_rejected(self):
        module = sample_module()
        nodes = module["graphs"][0]["nodes"]
        nodes[0]["op"] = "core.i32.add.checked"
        nodes[0]["inputs"] = {"left": "sum.value", "right": "b.value"}
        nodes[0]["outputs"] = {"value": "i32"}
        nodes[0]["attributes"] = {}
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_checked_overflow_fails(self):
        module = sample_module()
        module["graphs"][0]["nodes"][0]["attributes"]["value"] = 2147483647
        module["graphs"][0]["nodes"][1]["attributes"]["value"] = 1
        with self.assertRaises(NovaError):
            execute_module(module)


if __name__ == "__main__":
    unittest.main()
