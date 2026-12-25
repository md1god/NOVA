import unittest

from nova.core import Limits, NovaError, execute_module
from nova.errors import ErrorCategory, ErrorCode
from nova.pybackend import execute_module_compiled
from nova.numeric import matrix_matmul
from nova.text import parse_text


def run(body, inputs=None, backend=execute_module, **kwargs):
    module = parse_text("module matrix_test\ngraph main {\n" + body + "\n}\n")
    return backend(module, None, None, inputs or {}, **kwargs)


def both(body, inputs=None, **kwargs):
    interpreted = run(body, inputs, execute_module, **kwargs)
    compiled = run(body, inputs, execute_module_compiled, **kwargs)
    if interpreted != compiled:
        raise AssertionError((interpreted, compiled))
    return interpreted


class MatrixRuntimeTests(unittest.TestCase):
    def test_rectangular_transpose(self):
        body = """  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 3
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
"""
        self.assertEqual(both(body, {"matrix": [1, 2, 3, 4, 5, 6]}),
                         {"result": [1.0, 4.0, 2.0, 5.0, 3.0, 6.0]})

    def test_rectangular_matmul(self):
        body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 3
  columns: i32 = const 2
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        self.assertEqual(both(body, {"left": [1, 2, 3, 4, 5, 6],
                                     "right": [7, 8, 9, 10, 11, 12]}),
                         {"result": [58.0, 64.0, 139.0, 154.0]})

    def test_identity_and_zero_matrices(self):
        body = """  input matrix: f64[]
  identity: f64[] = const [1, 0, 0, 1]
  rows: i32 = const 2
  inner: i32 = const 2
  result: f64[] = core.f64m.matmul(left: matrix, right: identity, rows: rows, inner: inner, columns: inner)
  out result = result
"""
        self.assertEqual(both(body, {"matrix": [1e16, 1.0, -1e16, 2.0]}),
                         {"result": [1e16, 1.0, -1e16, 2.0]})

    def test_shape_mismatch_and_nonpositive_dimensions_fail_closed(self):
        mismatch = """  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
"""
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(mismatch, {"matrix": [1, 2, 3]}, backend)
        invalid = mismatch.replace("rows: i32 = const 2", "rows: i32 = const 0")
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(invalid, {"matrix": [1, 2, 3, 4]}, backend)

    def test_work_limit_is_enforced_before_computation(self):
        body = """  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
"""
        with self.assertRaises(NovaError):
            run(body, {"matrix": [1, 2, 3, 4]}, execute_module,
                limits=Limits(max_matrix_work=3))
        with self.assertRaises(NovaError):
            run(body, {"matrix": [1, 2, 3, 4]}, execute_module,
                limits=Limits(max_array_length=3))

    def test_matmul_work_limit_and_finite_product_sum_overflow_fail_closed(self):
        body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(body, {"left": [1, 2, 3, 4], "right": [1, 2, 3, 4]}, backend,
                    limits=Limits(max_matrix_work=7))
        scalar_body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 1
  inner: i32 = const 2
  columns: i32 = const 1
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(scalar_body, {"left": [1e308, 1e308], "right": [1.0, 1.0]}, backend)

    def test_direct_matmul_exact_sum_survives_intermediate_overflow(self):
        self.assertEqual(
            matrix_matmul([1e308, 1e308, -1e308], [1.0, 1.0, 1.0],
                          1, 3, 1, "direct matrix test", Limits()),
            (1e308,),
        )

    def test_direct_matmul_sum_overflow_is_a_nova_error(self):
        with self.assertRaises(NovaError):
            matrix_matmul([1e308, 1e308], [1.0, 1.0], 1, 2, 1,
                          "direct matrix test", Limits())

    def test_nonfinite_product_fails_closed_even_if_sum_could_cancel(self):
        body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 1
  inner: i32 = const 2
  columns: i32 = const 1
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        for backend in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError):
                run(body, {"left": [1e308, 1e308], "right": [10.0, -10.0]}, backend)


    def test_row_vector_transpose_is_column_and_is_involutive(self):
        body = """  input matrix: f64[]
  rows: i32 = const 1
  columns: i32 = const 3
  column: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  one: i32 = const 1
  restored: f64[] = core.f64m.transpose(matrix: column, rows: columns, columns: one)
  out column = column
  out restored = restored
"""
        result = both(body, {"matrix": [2, -3, 5]})
        self.assertEqual(result, {
            "column": [2.0, -3.0, 5.0],
            "restored": [2.0, -3.0, 5.0],
        })

    def test_matmul_exact_result_matches_interpreter_and_pybackend(self):
        body = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 2
  columns: i32 = const 3
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        self.assertEqual(
            both(body, {"left": [1, 2, 3, 4], "right": [5, 6, 7, 8, 9, 10]}),
            {"result": [21.0, 24.0, 27.0, 47.0, 54.0, 61.0]},
        )

    def test_invalid_matrix_shape_and_work_limit_have_structured_errors(self):
        mismatch = """  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
"""
        over_limit = """  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  inner: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
  out result = result
"""
        cases = (
            (mismatch, {"matrix": [1, 2, 3]}, Limits()),
            (over_limit, {"left": [1, 2, 3, 4], "right": [5, 6, 7, 8]},
             Limits(max_matrix_work=7)),
        )
        for body, inputs, limits in cases:
            for backend in (execute_module, execute_module_compiled):
                with self.subTest(backend=backend.__name__, limits=limits):
                    with self.assertRaises(NovaError) as caught:
                        run(body, inputs, backend, limits=limits)
                    self.assertEqual(caught.exception.code, ErrorCode.VALIDATION_ERROR)
                    self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)

if __name__ == "__main__":
    unittest.main()
