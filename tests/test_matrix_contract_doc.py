import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "spec" / "matrix-contract.md"


class MatrixContractDocTests(unittest.TestCase):
    def test_contract_matches_partial_runtime_and_is_grounded(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("PARTIAL runtime slice", text)
        self.assertIn("NOVA-ADR-0016", text)
        self.assertIn("NOVA-ADR-0028", text)
        self.assertIn("Browser/WASM remain unsupported", text)

    def test_shape_and_resource_rules_are_explicit(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in ("row-major", "rows * columns", "rows × inner × columns",
                       "positive i32 dimensions", "fail closed", "immutable"):
            self.assertIn(marker, text)

    def test_registered_operations_and_remaining_gaps_are_explicit(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("core.f64m.transpose", text)
        self.assertIn("core.f64m.matmul", text)
        self.assertIn("registered as version 1", text)
        self.assertIn("## 6. Remaining implementation and conformance gaps", text)

    def test_arabic_contract_is_present(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("## 7. العربية", text)
        self.assertIn("تنفيذ جزئي", text)


if __name__ == "__main__":
    unittest.main()
