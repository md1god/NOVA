"""Keep Native AOT claims aligned across NOVA's documentation and feature manifest."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeAOTDocumentationTests(unittest.TestCase):
    def test_readme_acknowledges_the_restricted_native_bootstrap_in_both_languages(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("`nova-native`", readme)
        self.assertIn("C11", readme)
        self.assertIn("مسار AOT أصليًا تجريبيًا محدودًا", readme)
        self.assertNotIn("Native CPU/GPU lowering remains future work", readme)
        self.assertNotIn("No native compiler backend", readme)
        self.assertNotIn("لا يوجد backend أصلي", readme)

    def test_support_matrix_has_an_explicit_native_executor_column_and_limits(self):
        support = (ROOT / "docs" / "support-matrix.md").read_text(encoding="utf-8")
        self.assertIn("Native AOT (C11 subset)", support)
        rows = [line for line in support.splitlines() if line.startswith("|")]
        self.assertEqual(len(rows[0].split("|")) - 2, 7)
        self.assertEqual(rows[1], "|---|---|---|---|---|---|---|")
        self.assertIn("wrapping add/sub/mul", support)
        self.assertIn("checked i32 add/sub/mul/div/rem", support)
        self.assertIn("**Native AOT boundary.**", support)
        self.assertIn("LLVM/MLIR/Cranelift selection remains deferred", support)
        self.assertIn("cross-compilation", support)
        self.assertIn("stable ABI/FFI", support)

    def test_native_feature_remains_partial_and_fails_closed_outside_its_subset(self):
        manifest = json.loads(
            (ROOT / "docs" / "FEATURE-STATUS.json").read_text(encoding="utf-8")
        )
        feature = next(
            item for item in manifest["features"]
            if item["id"] == "compiler.native-aot-bootstrap"
        )
        self.assertEqual(feature["status"], "partial")
        limits = " ".join(feature["limits"])
        for unsupported in ("i64/u64/f64", "cross-compilation", "stable ABI/FFI", "sandboxing"):
            self.assertIn(unsupported, limits)

    def test_type_operation_matrix_does_not_conflate_native_wasm_and_gpu(self):
        matrix = (ROOT / "docs" / "TYPE-OPERATION-MATRIX.md").read_text(encoding="utf-8")
        self.assertIn("Native CPU AOT backend", matrix)
        self.assertIn("WebAssembly backend", matrix)
        self.assertIn("GPU backend", matrix)
        self.assertIn("restricted scalar `i32`/`bool` only", matrix)
        self.assertIn("LLVM/MLIR/Cranelift selection requires benchmark", matrix)


if __name__ == "__main__":
    unittest.main()
