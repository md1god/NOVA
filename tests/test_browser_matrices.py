""""Cross-check browser matrix replay against the independent exact-rational oracle."""
import random
import unittest

from nova.receipt import digest, make_receipt
from nova.text import parse_text
from test_conformance_agreement import NODE, run_js
from tools.matrix_reference_oracle import matmul_reference, transpose_reference


MATRIX_MODULE = parse_text("""module matrix_browser_oracle
graph main {
  input matrix: f64[]
  input left: f64[]
  input right: f64[]
  rows: i32 = const 2
  columns: i32 = const 3
  inner: i32 = const 3
  product_columns: i32 = const 2
  transposed: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  product: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: product_columns)
  out transposed = transposed
  out product = product
}
""")


@unittest.skipUnless(NODE, "node is not installed")
class BrowserMatrixOracleTests(unittest.TestCase):
    def test_generated_and_adversarial_matrices_match_independent_oracle(self):
        rng = random.Random(0x53413442524F5753)
        cases = [
            (
                [1e308, -1e308, 5e-324, -0.0, 0.1, 2**53],
                [1e308, 1e308, -1e308, 1e16, 1.0, -1e16],
                [1.0, 0.0, 1.0, 0.0, 1.0, 1.0],
            ),
            (
                [0.0, -0.0, 5e-324, -5e-324, 0.1, -0.1],
                [1e16, 1.0, -1e16, 1.0, 0.1, -0.1],
                [1.0, 1.0, 1.0, -1.0, 2.0, 3.0],
            ),
        ]
        for _ in range(80):
            matrix = [rng.uniform(-20.0, 20.0) for _ in range(6)]
            left = [rng.uniform(-5.0, 5.0) for _ in range(6)]
            right = [rng.uniform(-5.0, 5.0) for _ in range(6)]
            cases.append((matrix, left, right))

        receipts = {}
        for index, (matrix, left, right) in enumerate(cases):
            expected_transpose = list(transpose_reference(matrix, 2, 3))
            expected_matmul = list(matmul_reference(left, right, 2, 3, 2))
            receipt = make_receipt(
                MATRIX_MODULE,
                inputs={"matrix": matrix, "left": left, "right": right},
            )
            self.assertEqual(receipt["result"]["transposed"], expected_transpose)
            self.assertEqual(receipt["result"]["product"], expected_matmul)
            receipts[str(index)] = receipt

        verdicts = run_js(receipts)
        self.assertEqual(
            {name: result["status"] for name, result in verdicts.items()},
            {name: "verified" for name in receipts},
        )

    def test_browser_rejects_resealed_matrix_shape_mismatch(self):
        receipt = make_receipt(
            MATRIX_MODULE,
            inputs={
                "matrix": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "left": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "right": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            },
        )
        receipt["inputs"]["matrix"] = [1.0, 2.0, 3.0]
        receipt["digests"]["inputs"] = digest(receipt["inputs"])
        verdict = run_js({"bad_shape": receipt})["bad_shape"]
        self.assertEqual(verdict["status"], "failed", verdict["problems"])
