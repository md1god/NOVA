import copy
import hashlib
import json
import unittest

from nova.bytes import to_bytes
from nova.core import NovaError, load_module, validate_module
from nova.receipt import canonical, digest, verify_receipt


def _base_module():
    return {
        "format": "nova.graph/0.1",
        "module": "u1_1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1,
                     "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "b", "op": "core.const", "version": 1,
                     "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 2}},
                    {"id": "sum", "op": "core.i32.add.checked", "version": 1,
                     "inputs": {"left": "a.value", "right": "b.value"},
                     "outputs": {"value": "i32"}, "attributes": {}},
                ],
                "outputs": {"answer": "sum.value"},
            }
        ],
    }


class CanonicalSerializationTests(unittest.TestCase):
    def test_canonical_json_is_sorted_ascii_and_compact(self):
        value = {"z": 1, "a": [2, {"y": True, "x": chr(233)}]}
        self.assertEqual(canonical(value), '{"a":[2,{"x":"\\u00e9","y":true}],"z":1}')
        self.assertEqual(digest(value), hashlib.sha256(canonical(value).encode("ascii")).hexdigest())

    def test_canonical_rejects_non_finite_numbers(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(NovaError):
                    canonical([bad])

    def test_load_module_rejects_duplicate_keys_and_non_finite_numbers(self):
        with self.assertRaisesRegex(NovaError, "Duplicate JSON object key"):
            load_module('{"format":"nova.graph/0.1","format":"nova.graph/0.1","graphs":[]}')
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                with self.assertRaises(NovaError):
                    load_module('{"format":"nova.graph/0.1","graphs":[],"x":' + token + '}')


class IdentifierAndSchemaTests(unittest.TestCase):
    def test_closed_schema_rejects_source_map_like_unknown_fields(self):
        module = _base_module()
        module["sourceMap"] = {}
        with self.assertRaisesRegex(NovaError, "unknown field"):
            validate_module(module)
        graph = _base_module()
        graph["graphs"][0]["source_map"] = []
        with self.assertRaisesRegex(NovaError, "unknown field"):
            validate_module(graph)
        node = _base_module()
        node["graphs"][0]["nodes"][0]["sourceMap"] = {"line": 1}
        with self.assertRaisesRegex(NovaError, "unknown field"):
            validate_module(node)

    def test_graph_and_node_ids_must_be_unique_and_non_empty(self):
        dup_graph = _base_module()
        dup_graph["graphs"].append(copy.deepcopy(dup_graph["graphs"][0]))
        with self.assertRaisesRegex(NovaError, "Duplicate graph name"):
            validate_module(dup_graph)

        bad_name = _base_module()
        bad_name["graphs"][0]["name"] = "   "
        with self.assertRaisesRegex(NovaError, "non-empty name"):
            validate_module(bad_name)

        dup_node = _base_module()
        dup_node["graphs"][0]["nodes"][1]["id"] = "a"
        with self.assertRaisesRegex(NovaError, "duplicate node id"):
            validate_module(dup_node)

    def test_capability_name_and_authority_are_validated(self):
        module = _base_module()
        module["graphs"][0]["capabilities"] = {"bad-name": "Trace.Write"}
        with self.assertRaisesRegex(NovaError, "invalid capability name"):
            validate_module(module)
        module["graphs"][0]["capabilities"] = {"cap": "trace.write"}
        with self.assertRaisesRegex(NovaError, "authority"):
            validate_module(module)

    def test_value_reference_shape_is_validated(self):
        module = _base_module()
        module["graphs"][0]["nodes"][2]["inputs"]["left"] = "a"
        with self.assertRaisesRegex(NovaError, "node_id.output_name"):
            validate_module(module)


class ValidationAndVersionTests(unittest.TestCase):
    def test_format_and_operation_version_are_fail_closed(self):
        bad_format = _base_module()
        bad_format["format"] = "nova.graph/0.2"
        with self.assertRaisesRegex(NovaError, "Unsupported or missing format"):
            validate_module(bad_format)

        bad_version = _base_module()
        bad_version["graphs"][0]["nodes"][0]["version"] = 2
        with self.assertRaisesRegex(NovaError, "unsupported operation version"):
            validate_module(bad_version)

    def test_validation_is_deterministic_and_rejects_cycles(self):
        module = _base_module()
        module["graphs"][0]["nodes"].reverse()
        self.assertEqual(validate_module(module), {"main": ["a", "b", "sum"]})
        self.assertEqual(validate_module(copy.deepcopy(module)), {"main": ["a", "b", "sum"]})

        cycle = _base_module()
        nodes = cycle["graphs"][0]["nodes"]
        nodes[0]["op"] = "core.i32.add.checked"
        nodes[0]["inputs"] = {"left": "sum.value", "right": "b.value"}
        nodes[0]["outputs"] = {"value": "i32"}
        nodes[0]["attributes"] = {}
        with self.assertRaisesRegex(NovaError, "cycle"):
            validate_module(cycle)

    def test_requires_entries_must_reference_existing_bool_nodes(self):
        module = _base_module()
        module["graphs"][0]["requires"] = ["missing"]
        with self.assertRaisesRegex(NovaError, "requires refers to unknown node"):
            validate_module(module)

        module = _base_module()
        module["graphs"][0]["requires"] = ["sum"]
        with self.assertRaisesRegex(NovaError, "must be a bool node"):
            validate_module(module)

    def test_bytes_constant_normalizes_to_tuple_and_exports_as_list(self):
        value = to_bytes([0, 255, 1], "test bytes", 16)
        self.assertEqual(value, (0, 255, 1))
        self.assertEqual(list(value), [0, 255, 1])

    def test_receipt_verification_rejects_unknown_format_and_fields(self):
        self.assertEqual(verify_receipt({"format": "nova.receipt/9.9"}), [
            "Not a nova.receipt/0.1, nova.receipt/0.2, or nova.receipt/0.3 receipt."
        ])
        bad = {
            "format": "nova.receipt/0.1",
            "graph": "main",
            "module": _base_module(),
            "inputs": {},
            "result": {"answer": 3},
            "digests": {},
            "backends": ["interpreter", "python"],
            "sourceMap": {},
        }
        problems = verify_receipt(bad)
        self.assertTrue(any("Unknown receipt field" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
