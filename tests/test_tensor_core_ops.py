import unittest

from nova.core import Budget, Limits, NovaError, execute_module, validate_module
from nova.errors import ErrorCode
from nova.native import compile_graph as native_compile
from nova.pybackend import execute_module_compiled
from nova.text import parse_text
from nova.wasm import compile_graph as wasm_compile

EXECUTORS = (execute_module, execute_module_compiled)

WINDOWS = """graph main {
  input x: f64[]
  input w: i32
  input s: i32
  m: f64[] = core.stream.f64.window.mean(series: x, window: w, step: s)
  t: f64[] = core.stream.f64.window.sum(series: x, window: w, step: s)
  out mean = m
  out sum = t
}
"""

TENSOR = """graph main {
  input x: f64[]
  input d: f64[]
  input i: f64[]
  t: tensor = core.tensor.f64.reshape(array: x, shape: d)
  s: f64[] = core.tensor.f64.shape(tensor: t)
  f: f64[] = core.tensor.f64.flatten(tensor: t)
  v: f64 = core.tensor.f64.index(tensor: t, indices: i)
  out shape = s
  out flat = f
  out value = v
}
"""


class TensorCoreOpTests(unittest.TestCase):
    def both(self, source, **kwargs):
        results = [run(parse_text(source), **kwargs) for run in EXECUTORS]
        self.assertEqual(results[0], results[1])
        return results[0]

    def fails(self, source, code=ErrorCode.INVALID_INPUT, **kwargs):
        for run in EXECUTORS:
            with self.subTest(run=run.__name__), self.assertRaises(NovaError) as caught:
                run(parse_text(source), **kwargs)
            self.assertEqual(caught.exception.code, code)

    def test_stream_windows(self):
        self.assertEqual(self.both(WINDOWS, inputs={"x": [1, 2, 3, 4, 5], "w": 2, "s": 2}),
                         {"mean": [1.5, 3.5], "sum": [3.0, 7.0]})

    def test_stream_window_bounds_fail_closed(self):
        for x, w, s in (([], 1, 1), ([1.0], 2, 1), ([1.0], 0, 1), ([1.0], 1, 0)):
            self.fails(WINDOWS, inputs={"x": x, "w": w, "s": s})
        self.fails(WINDOWS, ErrorCode.LIMIT_EXCEEDED,
                   inputs={"x": [1.0] * 10_000, "w": 5_000, "s": 1})

    def test_tensor_reshape_shape_flatten_index(self):
        out = self.both(TENSOR, inputs={"x": [1, 2, 3, 4, 5, 6], "d": [2, 3], "i": [1, 0]})
        self.assertEqual(out, {"shape": [2.0, 3.0], "flat": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "value": 4.0})

    def test_tensor_bad_shapes_and_indices_fail_closed(self):
        x = [1.0, 2.0, 3.0, 4.0]
        for d, i in (([3], [0]), ([2.5, 2], [0, 0]), ([-2, -2], [0, 0]), ([], [0]),
                     ([1, 1, 1, 2, 2], [0]), ([2, 2], [0]), ([2, 2], [2, 0]), ([2, 2], [0.5, 0])):
            with self.subTest(shape=d, indices=i):
                self.fails(TENSOR, inputs={"x": x, "d": d, "i": i})

    def test_work_budget_counts_window_cost(self):
        with self.assertRaises(NovaError) as caught:
            execute_module(parse_text(WINDOWS), inputs={"x": [1.0] * 100, "w": 50, "s": 1},
                           budget=Budget(max_work=1000))
        self.assertEqual(caught.exception.code, ErrorCode.WORK_BUDGET_EXCEEDED)

    def test_a_tensor_is_not_an_input_constant_or_output(self):
        for source in (
            "graph main {\n input t: tensor\n s: f64[] = core.tensor.f64.shape(tensor: t)\n out s = s\n}\n",
            "graph main {\n input x: f64[]\n t: tensor = core.tensor.f64.reshape(array: x, shape: x)\n out t = t\n}\n",
        ):
            with self.assertRaises(NovaError):
                validate_module(parse_text(source))

    def test_unsupported_backends_reject(self):
        for source in (WINDOWS, TENSOR):
            for build in (wasm_compile, native_compile):
                with self.subTest(build=build.__module__), self.assertRaises(NovaError):
                    build(parse_text(source))


if __name__ == "__main__":
    unittest.main()
