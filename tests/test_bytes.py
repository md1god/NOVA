import unittest

from nova import core, pybackend, text, wasm
from nova.errors import NovaError


def _bytes_module(value):
    return {
        "format": "nova.graph/0.1",
        "module": "bytes_demo",
        "graphs": [{
            "name": "main",
            "nodes": [
                {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": value}},
            ],
            "outputs": {"value": "b.value"},
        }],
    }


class BytesTypeTests(unittest.TestCase):
    def test_bytes_const_roundtrip(self):
        self.assertEqual(core.execute_module(_bytes_module([0, 1, 255, 72])), {"value": [0, 1, 255, 72]})

    def test_bytes_empty(self):
        self.assertEqual(core.execute_module(_bytes_module([])), {"value": []})

    def test_bytes_input_output(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "data", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"data": "data.value"},
            }],
        }
        self.assertEqual(core.execute_module(module, inputs={"data": [1, 2, 3]}), {"data": [1, 2, 3]})

    def test_bytes_input_rejects_non_bytes(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "data", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"data": "data.value"},
            }],
        }
        with self.assertRaisesRegex(NovaError, "bytes"):
            core.execute_module(module, inputs={"data": "hello"})
        with self.assertRaisesRegex(NovaError, "bytes|integer byte"):
            core.execute_module(module, inputs={"data": [256]})

    def test_bytes_const_rejects_bad_values(self):
        with self.assertRaisesRegex(NovaError, "integer byte value|bytes constant"):
            core.validate_module(_bytes_module([0, -1]))
        with self.assertRaisesRegex(NovaError, "integer byte value|bytes constant"):
            core.validate_module(_bytes_module([256]))
        with self.assertRaisesRegex(NovaError, "integer byte value|bytes constant"):
            core.validate_module(_bytes_module(["a"]))
        with self.assertRaisesRegex(NovaError, "bytes constant"):
            core.validate_module(_bytes_module("hi"))

    def test_bytes_eq_len_get_slice_concat(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [10, 20, 30]}},
                    {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [10, 20, 30]}},
                    {"id": "c", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [10, 20]}},
                    {"id": "eq", "op": "core.bytes.eq", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                    {"id": "neq", "op": "core.bytes.eq", "version": 1, "inputs": {"left": "a.value", "right": "c.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                    {"id": "ln", "op": "core.bytes.len", "version": 1, "inputs": {"value": "a.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "idx", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "got", "op": "core.bytes.get", "version": 1, "inputs": {"value": "a.value", "index": "idx.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                    {"id": "s0", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "s1", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 3}},
                    {"id": "sl", "op": "core.bytes.slice", "version": 1, "inputs": {"value": "a.value", "start": "s0.value", "end": "s1.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                    {"id": "cat", "op": "core.bytes.concat", "version": 1, "inputs": {"left": "c.value", "right": "sl.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"eq": "eq.value", "neq": "neq.value", "len": "ln.value", "got": "got.value", "sl": "sl.value", "cat": "cat.value"},
            }],
        }
        self.assertEqual(core.execute_module(module), {
            "eq": True, "neq": False, "len": 3, "got": 20, "sl": [20, 30], "cat": [10, 20, 20, 30],
        })

    def test_bytes_get_out_of_bounds(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [1]}},
                    {"id": "i", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "got", "op": "core.bytes.get", "version": 1, "inputs": {"value": "a.value", "index": "i.value"}, "outputs": {"value": "i32"}, "attributes": {}},
                ],
                "outputs": {"got": "got.value"},
            }],
        }
        with self.assertRaisesRegex(NovaError, "out of range"):
            core.execute_module(module)

    def test_bytes_slice_bounds_checked(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {"value": [1, 2, 3]}},
                    {"id": "s", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 2}},
                    {"id": "e", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "sl", "op": "core.bytes.slice", "version": 1, "inputs": {"value": "a.value", "start": "s.value", "end": "e.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"sl": "sl.value"},
            }],
        }
        with self.assertRaisesRegex(NovaError, "slice bounds"):
            core.execute_module(module)

    def test_bytes_concat_limit_fail_closed(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {}},
                    {"id": "b", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {}},
                    {"id": "c", "op": "core.bytes.concat", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"c": "c.value"},
            }],
        }
        with self.assertRaisesRegex(NovaError, "exceeds the limit|bytes length"):
            core.execute_module(module, inputs={"a": [1, 2, 3], "b": [4, 5]}, limits=core.Limits(max_array_length=4))

    def test_text_parses_bytes_const_and_ops(self):
        src = '''
module m
graph main {
  a: bytes = const [72, 101, 108, 108, 111]
  b: bytes = const [33]
  hi: bytes = core.bytes.concat(left: a, right: b)
  n: i32 = core.bytes.len(value: hi)
  i: i32 = const 1
  v: i32 = core.bytes.get(value: hi, index: i)
  out hi = hi
  out n = n
  out v = v
}
'''
        module = text.parse_text(src)
        self.assertEqual(core.execute_module(module), {"hi": [72, 101, 108, 108, 111, 33], "n": 6, "v": 101})

    def test_pybackend_supports_bytes(self):
        src = '''
module m
graph main {
  a: bytes = const [1, 2]
  b: bytes = const [3]
  c: bytes = core.bytes.concat(left: a, right: b)
  out c = c
}
'''
        module = text.parse_text(src)
        self.assertEqual(pybackend.execute_module_compiled(module), {"c": [1, 2, 3]})

    def test_wasm_fails_closed_for_bytes(self):
        module = _bytes_module([1, 2, 3])
        with self.assertRaises(wasm.WasmUnsupported) as ctx:
            wasm.compile_graph(module)
        self.assertIn("unsupported by the wasm backend", str(ctx.exception))
        self.assertIn("bytes", str(ctx.exception))

    def test_wasm_fails_closed_for_bytes_op(self):
        src = '''
module m
graph main {
  a: bytes = const [1]
  b: bytes = const [1]
  eq: bool = core.bytes.eq(left: a, right: b)
  out eq = eq
}
'''
        module = text.parse_text(src)
        with self.assertRaises(wasm.WasmUnsupported) as ctx:
            wasm.compile_graph(module)
        self.assertIn("unsupported by the wasm backend", str(ctx.exception))

    def test_wasm_fails_closed_for_bytes_input(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "data", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bytes"}, "attributes": {}},
                ],
                "outputs": {"data": "data.value"},
            }],
        }
        with self.assertRaises(wasm.WasmUnsupported):
            wasm.compile_graph(module)

    def test_wasm_execute_fails_closed_for_bytes(self):
        # Execution path must also fail closed (no silent miscompile/fallback).
        module = _bytes_module([9, 8])
        with self.assertRaises(wasm.WasmUnsupported):
            wasm.execute_module_wasm(module)

    def test_wasm_unsupported_attribute_on_bytes_boundary(self):
        # The boundary is the bytes type/op itself (not a later accidental support claim).
        self.assertTrue(getattr(wasm.WasmUnsupported, "unsupported_by_backend", False))


if __name__ == "__main__":
    unittest.main()
