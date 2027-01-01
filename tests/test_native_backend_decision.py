import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NativeBackendDecisionTests(unittest.TestCase):
    def test_decision_record_exists_with_required_content(self):
        text = (ROOT / "docs" / "decisions" / "native-backend-selection.md").read_text(encoding="utf-8")
        for marker in (
            "# Native backend selection (U4-2)",
            "## Options considered",
            "Cranelift",
            "LLVM",
            "MLIR",
            "## Decision (provisional)",
            "## Exit criteria",
        ):
            self.assertIn(marker, text)


if __name__ == "__main__":
    unittest.main()
