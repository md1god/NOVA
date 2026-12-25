import unittest

from nova import core
from nova.errors import NovaError


class DeterministicListBasicsTests(unittest.TestCase):
    """S1-4 minimal slice: bytes is the delivered deterministic sequence/list-like type.

    Generic list<T> surface remains BLOCKED by C3/C11 naming/registry decisions.
    These tests pin deterministic bytes sequence behavior and fail-closed boundaries.
    """

    def test_bytes_concat_is_deterministic_and_non_mutating(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [1, 2]}},
                    {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [3]}},
                    {"id": "c", "op": "core.bytes.concat", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                    {"id": "c2", "op": "core.bytes.concat", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                    {"id": "eq", "op": "core.bytes.eq", "version": 1, "inputs": {"left": "c.value", "right": "c2.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                ],
                "outputs": {"a": "a.value", "c": "c.value", "eq": "eq.value"},
            }],
        }
        out1 = core.execute_module(module)
        out2 = core.execute_module(module)
        self.assertEqual(out1, out2)
        self.assertEqual(out1, {"a": [1, 2], "c": [1, 2, 3], "eq": True})

    def test_bytes_slice_is_deterministic(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [9, 8, 7, 6]}},
                    {"id": "s", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "e", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 3}},
                    {"id": "sl", "op": "core.bytes.slice", "version": 1, "inputs": {"value": "a.value", "start": "s.value", "end": "e.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"sl": "sl.value"},
            }],
        }
        self.assertEqual(core.execute_module(module), {"sl": [8, 7]})

    def test_generic_list_type_is_fail_closed(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "xs", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "list<i32>"}, "attributes": {}},
                ],
                "outputs": {"xs": "xs.value"},
            }],
        }
        with self.assertRaises(NovaError):
            core.validate_module(module)


if __name__ == "__main__":
    unittest.main()
