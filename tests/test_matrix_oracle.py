import random
import unittest

from nova.core import execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text
from tools.matrix_reference_oracle import matmul_reference, transpose_reference


def run(op, inputs, source, backend):
    module = parse_text(source)
    return backend(module, inputs=inputs)


class IndependentMatrixOracleTests(unittest.TestCase):
    def test_oracle_golden_vectors(self):
        self.assertEqual(transpose_reference([1, 2, 3, 4, 5, 6], 2, 3),
                         (1.0, 4.0, 2.0, 5.0, 3.0, 6.0))
        self.assertEqual(matmul_reference([1, 2, 3, 4, 5, 6],
                                          [7, 8, 9, 10, 11, 12], 2, 3, 2),
                         (58.0, 64.0, 139.0, 154.0))
        self.assertEqual(matmul_reference([1e16, 1.0, -1e16],
                                          [1.0, 1.0, 1.0], 1, 3, 1), (1.0,))
        self.assertEqual(matmul_reference([1e308, 1e308, -1e308],
                                          [1.0, 1.0, 1.0], 1, 3, 1), (1e308,))

    def test_interpreter_and_compiled_backend_match_exact_oracle(self):
        transpose_module = """module matrix_oracle
 graph main {
  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 3
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
 }
"""
        matmul_module = """module matrix_oracle
 graph main {
  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 3
  columns: i32 = const 2
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
 }
"""
        rng = random.Random(0x4D4154524958)
        for _ in range(80):
            matrix = [rng.uniform(-20, 20) for _ in range(6)]
            left = [rng.uniform(-5, 5) for _ in range(6)]
            right = [rng.uniform(-5, 5) for _ in range(6)]
            expected_t = list(transpose_reference(matrix, 2, 3))
            expected_m = list(matmul_reference(left, right, 2, 3, 2))
            for backend in (execute_module, execute_module_compiled):
                self.assertEqual(run("transpose", {"matrix": matrix}, transpose_module, backend)["result"],
                                 expected_t)
                self.assertEqual(run("matmul", {"left": left, "right": right}, matmul_module, backend)["result"],
                                 expected_m)

    def test_oracle_rejects_shape_mismatch_and_overflow(self):
        with self.assertRaises(ValueError):
            transpose_reference([1.0], 2, 2)
        with self.assertRaises(ValueError):
            matmul_reference([1e308], [10.0], 1, 1, 1)


if __name__ == "__main__":
    unittest.main()
