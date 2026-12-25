import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "spec" / "matrix-contract.md"


class MatrixContractDocTests(unittest.TestCase):
    def test_contract_is_spec_only_and_grounded(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("PROPOSED, spec-first only", text)
        self.assertIn("NOVA-ADR-0016", text)
        self.assertIn("NOVA-ADR-0028", text)
        self.assertIn("No matrix runtime type or operation is implemented", text)

    def test_shape_and_resource_rules_are_explicit(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in ("row-major", "rows * columns", "rows×inner×columns",
                       "positive i32 dimensions", "fail closed", "immutable"):
            self.assertIn(marker, text)

    def test_candidate_operations_and_open_decisions_are_not_claimed_as_shipped(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("core.f64m.transpose", text)
        self.assertIn("core.f64m.matmul", text)
        self.assertIn("These names and signatures are proposals", text)
        self.assertIn("## 6. Open decisions before runtime implementation", text)

    def test_arabic_contract_is_present(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("## 7. العربية", text)
        self.assertIn("لا تضيف نوع مصفوفة أو عمليات تنفيذية", text)


if __name__ == "__main__":
    unittest.main()
