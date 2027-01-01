import unittest

from nova.core import NovaError, execute_module, load_module, validate_module
from nova.pybackend import execute_module_compiled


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

    def test_load_module_rejects_oversized_inline_string_early(self):
        # char-count guard rejects before encoding (UTF-8 bytes >= codepoint count)
        import nova.core as core
        old = core.MAX_MODULE_BYTES
        try:
            core.MAX_MODULE_BYTES = 8
            with self.assertRaisesRegex(NovaError, "exceeds"):
                core.load_module("x" * 9)
        finally:
            core.MAX_MODULE_BYTES = old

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

    def test_path_object_with_nul_raises_structured_nova_error(self):
        from pathlib import Path
        with self.assertRaisesRegex(NovaError, "Invalid module path"):
            load_module(Path("not\x00a\x00path"))

    def test_invalid_path_probe_falls_back_to_json_error_for_nul_text(self):
        with self.assertRaisesRegex(NovaError, "Invalid NOVA JSON"):
            load_module("not\x00a\x00path")

    def test_whitespace_prefixed_json_bypasses_path_probe(self):
        import json
        from unittest.mock import patch
        data = {"format": "nova.graph/0.1", "graphs": []}
        raw = "  " + json.dumps(data)
        with patch("pathlib.Path.exists", side_effect=AssertionError("unexpected path probe")):
            self.assertEqual(load_module(raw), data)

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


class RegisteredIntegerAndBooleanOperationTests(unittest.TestCase):
    @staticmethod
    def execute_both(module):
        reference = execute_module(module)
        compiled = execute_module_compiled(module)
        if reference != compiled:
            raise AssertionError((reference, compiled))
        return reference

    @staticmethod
    def binary_graph(op, left, right, value_type="i32", output_type="i32"):
        return {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    const("left", left, value_type),
                    const("right", right, value_type),
                    {"id": "result", "op": op, "version": 1,
                     "inputs": {"left": "left.value", "right": "right.value"},
                     "outputs": {"value": output_type}, "attributes": {}},
                ],
                "outputs": {"result": "result.value"},
            }],
        }

    def test_checked_sub_mul_div_and_remainder_as_graph_operations(self):
        cases = (
            ("core.i32.sub.checked", 19, 23, -4),
            ("core.i32.mul.checked", 6, 7, 42),
            ("core.i32.div.checked", -7, 2, -3),
            ("core.i32.div.checked", 7, -2, -3),
            ("core.i32.rem.checked", -7, 2, -1),
            ("core.i32.rem.checked", 7, -2, 1),
            ("core.i32.rem.checked", -(2**31), -1, 0),
        )
        for op, left, right, expected in cases:
            with self.subTest(op=op, left=left, right=right):
                self.assertEqual(self.execute_both(self.binary_graph(op, left, right)), {"result": expected})

        failing = (
            ("core.i32.sub.checked", 2**31 - 1, -1),
            ("core.i32.mul.checked", 2**30, 4),
            ("core.i32.div.checked", -(2**31), -1),
            ("core.i32.div.checked", 7, 0),
            ("core.i32.rem.checked", 7, 0),
        )
        for op, left, right in failing:
            with self.subTest(op=op, left=left, right=right):
                for executor in (execute_module, execute_module_compiled):
                    with self.assertRaises(NovaError):
                        executor(self.binary_graph(op, left, right))

    def test_each_wrapping_graph_operation_at_signed_boundary(self):
        cases = (
            ("core.i32.add.wrapping", 2**31 - 1, 1, -(2**31)),
            ("core.i32.sub.wrapping", -(2**31), 1, 2**31 - 1),
            ("core.i32.mul.wrapping", 2**30, 4, 0),
        )
        for op, left, right, expected in cases:
            with self.subTest(op=op):
                self.assertEqual(self.execute_both(self.binary_graph(op, left, right)), {"result": expected})

    def test_all_i32_comparisons_on_equal_and_signed_extremes(self):
        operations = {
            "core.i32.eq": lambda a, b: a == b,
            "core.i32.ne": lambda a, b: a != b,
            "core.i32.lt": lambda a, b: a < b,
            "core.i32.le": lambda a, b: a <= b,
            "core.i32.gt": lambda a, b: a > b,
            "core.i32.ge": lambda a, b: a >= b,
        }
        pairs = ((-(2**31), 2**31 - 1), (2**31 - 1, -(2**31)), (7, 7), (-1, 0))
        for op, expected_fn in operations.items():
            for left, right in pairs:
                with self.subTest(op=op, left=left, right=right):
                    expected = expected_fn(left, right)
                    graph = self.binary_graph(op, left, right, output_type="bool")
                    self.assertEqual(self.execute_both(graph), {"result": expected})

    def test_boolean_and_or_not_truth_tables_as_graph_operations(self):
        for left in (False, True):
            for right in (False, True):
                and_graph = self.binary_graph("core.bool.and", left, right, "bool", "bool")
                or_graph = self.binary_graph("core.bool.or", left, right, "bool", "bool")
                self.assertEqual(self.execute_both(and_graph), {"result": left and right})
                self.assertEqual(self.execute_both(or_graph), {"result": left or right})

            not_graph = {
                "format": "nova.graph/0.1",
                "graphs": [{
                    "name": "main",
                    "nodes": [
                        const("value", left, "bool"),
                        {"id": "result", "op": "core.bool.not", "version": 1,
                         "inputs": {"value": "value.value"},
                         "outputs": {"value": "bool"}, "attributes": {}},
                    ],
                    "outputs": {"result": "result.value"},
                }],
            }
            self.assertEqual(self.execute_both(not_graph), {"result": not left})

    def test_select_takes_each_branch_for_i32_and_bool(self):
        for value_type, true_value, false_value in (
            ("i32", 17, -9),
            ("bool", True, False),
        ):
            for condition, expected in ((True, true_value), (False, false_value)):
                graph = {
                    "format": "nova.graph/0.1",
                    "graphs": [{
                        "name": "main",
                        "nodes": [
                            const("condition", condition, "bool"),
                            const("if_true", true_value, value_type),
                            const("if_false", false_value, value_type),
                            {"id": "result", "op": "core.bool.select", "version": 1,
                             "inputs": {"condition": "condition.value",
                                        "if_true": "if_true.value", "if_false": "if_false.value"},
                             "outputs": {"value": value_type}, "attributes": {}},
                        ],
                        "outputs": {"result": "result.value"},
                    }],
                }
                with self.subTest(value_type=value_type, condition=condition):
                    self.assertEqual(self.execute_both(graph), {"result": expected})

if __name__ == "__main__":
    unittest.main()
