import array
import unittest

from nova.ffi.python import NovaPythonBridge, PythonBinding, from_f64_list, to_f64_list, try_numpy_array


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


class PythonBindingsTests(unittest.TestCase):
    def test_descriptor_validate(self):
        b = PythonBinding("nova.core", "run", "(i32)->i32", "copied", "exception")
        b.validate()
        with self.assertRaises(ValueError):
            PythonBinding("nova.core", "run", "(i32)->i32", "owned", "exception").validate()

    def test_real_bridge_call_and_callable(self):
        bridge = NovaPythonBridge(MOD)
        out = bridge.call("main", {})
        self.assertEqual(out["sum"], 42)
        fn = bridge.make_callable("main", [])
        self.assertEqual(fn()["sum"], 42)

    def test_scientific_interop_stdlib(self):
        vals = to_f64_list(array.array("d", [1.0, 2.5, 3.0]))
        self.assertEqual(vals, [1.0, 2.5, 3.0])
        back = from_f64_list(vals, as_array=True)
        self.assertIsInstance(back, array.array)
        self.assertEqual(back.typecode, "d")
        arr = try_numpy_array([1.0, 2.0])
        self.assertTrue(hasattr(arr, "__len__"))
        self.assertAlmostEqual(float(arr[1]), 2.0)

if __name__ == "__main__":
    unittest.main()
