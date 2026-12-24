import unittest

from nova.core import NovaError, execute_module, load_module, validate_module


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


def const(node_id, value, value_type="i32"):
    return {"id": node_id, "op": "core.const", "version": 1,
            "inputs": {}, "outputs": {"value": value_type},
            "attributes": {"value": value}}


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

    def test_non_string_operation_is_rejected_cleanly(self):
        module = sample_module()
        module["graphs"][0]["nodes"][0]["op"] = []
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_type_mismatch_is_rejected(self):
        module = sample_module()
        module["graphs"][0]["nodes"][1]["outputs"]["value"] = "bool"
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_unhashable_operation_output_type_is_a_nova_error(self):
        module = sample_module()
        module["graphs"][0]["nodes"][2]["outputs"]["value"] = []
        with self.assertRaisesRegex(NovaError, "unsupported output type"):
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

    def test_operation_rejects_wrong_input_names(self):
        module = sample_module()
        module["graphs"][0]["nodes"][2]["inputs"] = {
            "a": "a.value", "b": "b.value"
        }
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_operation_rejects_unexpected_attributes(self):
        module = sample_module()
        module["graphs"][0]["nodes"][2]["attributes"] = {"mode": "fast"}
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_unsigned_constant_rejects_negative_value(self):
        module = {"format": "nova.graph/0.1", "graphs": [{
            "name": "main", "nodes": [const("n", -1, "u32")],
            "outputs": {"value": "n.value"}
        }]}
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_i64_constant_enforces_width(self):
        module = {"format": "nova.graph/0.1", "graphs": [{
            "name": "main", "nodes": [const("n", 2**63, "i64")],
            "outputs": {"value": "n.value"}
        }]}
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_duplicate_graph_names_are_rejected(self):
        module = sample_module()
        module["graphs"].append(dict(module["graphs"][0]))
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_unhashable_graph_name_is_a_nova_validation_error(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{"name": [], "nodes": [], "outputs": {}}],
        }
        with self.assertRaisesRegex(NovaError, "non-empty name"):
            validate_module(module)

    def test_load_module_accepts_long_single_line_json(self):
        import json
        raw = json.dumps(sample_module(), separators=(",", ":"))
        self.assertGreater(len(raw), 255)
        self.assertEqual(load_module(raw), sample_module())

    def test_load_module_rejects_duplicate_json_keys_at_any_depth(self):
        import json
        raw = json.dumps(sample_module(), separators=(",", ":"))
        duplicate_root = raw.replace(
            '"format":"nova.graph/0.1"',
            '"format":"nova.graph/0.1","format":"nova.graph/0.1"',
            1,
        )
        duplicate_nested = raw.replace(
            '"outputs":{"value":"i32"}',
            '"outputs":{"value":"i32","value":"i32"}',
            1,
        )
        for source in (duplicate_root, duplicate_nested):
            with self.subTest(source=source[:100]):
                with self.assertRaisesRegex(NovaError, "Duplicate JSON object key"):
                    load_module(source)

    def test_load_module_rejects_non_object_json(self):
        with self.assertRaises(NovaError):
            load_module("[]")


class LoadModuleSourceTests(unittest.TestCase):
    def test_short_text_matching_existing_file_loads_file(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sample.json"
            data = {"format": "nova.graph/0.1", "graphs": []}
            p.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_module(str(p)), data)

    def test_json_object_text_is_parsed_as_json_even_if_file_with_that_name_exists(self):
        import os
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                Path("{}").write_text("not json", encoding="utf-8")
                self.assertEqual(load_module("{}"), {})
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()


class LargeGraphPerformanceTests(unittest.TestCase):
    def test_long_dependency_chain_validates_quickly(self):
        import time
        from nova.core import execute_module
        n = 4000
        nodes = [{"id": "n0", "op": "core.const", "version": 1, "inputs": {},
                  "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                 {"id": "one", "op": "core.const", "version": 1, "inputs": {},
                  "outputs": {"value": "i32"}, "attributes": {"value": 0}}]
        for i in range(1, n):
            nodes.append({"id": f"n{i}", "op": "core.i32.add.checked", "version": 1,
                          "inputs": {"left": f"n{i-1}.value", "right": "one.value"},
                          "outputs": {"value": "i32"}, "attributes": {}})
        module = {"format": "nova.graph/0.1",
                  "graphs": [{"name": "chain", "nodes": nodes, "outputs": {"r": f"n{n-1}.value"}}]}
        start = time.monotonic()
        result = execute_module(module)
        self.assertEqual(result, {"r": 1})
        self.assertLess(time.monotonic() - start, 3.0)


class DivisionSemanticsTests(unittest.TestCase):
    def test_division_matches_c_style_truncation_on_a_grid(self):
        from nova.core import i32_div, i32_rem
        import math
        for a in range(-20, 21):
            for b in [x for x in range(-7, 8) if x]:
                q, r = i32_div(a, b, "t"), i32_rem(a, b, "t")
                self.assertEqual(q, math.trunc(a / b), (a, b))
                self.assertEqual(a, q * b + r, (a, b))
                self.assertTrue(r == 0 or (r < 0) == (a < 0), (a, b))
                self.assertLess(abs(r), abs(b))


class WrappingSemanticsTests(unittest.TestCase):
    def test_wrap_matches_c_int32_oracle(self):
        import ctypes
        from nova.core import wrap_i32
        samples = list(range(-70000, 70000, 997)) + [
            s * 2**31 + d for s in (-3, -2, -1, 0, 1, 2, 3) for d in (-2, -1, 0, 1, 2)] + [2**62, -2**62, 2**64 - 1]
        for value in samples:
            self.assertEqual(wrap_i32(value), ctypes.c_int32(value).value, value)
