"""Keep security and receipt-scope documentation aligned with implemented support."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THREAT_MODEL = (ROOT / "docs" / "THREAT_MODEL.md").read_text(encoding="utf-8")
SUPPORT_MATRIX = (ROOT / "docs" / "support-matrix.md").read_text(encoding="utf-8")


class ThreatModelDocumentationTests(unittest.TestCase):
    def test_receipt_versions_and_effect_assumptions_are_explicit(self):
        for marker in (
            "nova.receipt/0.1", "nova.receipt/0.2", "nova.receipt/0.3",
            "trustedBase", "Trace.Write", "host-grant assumption",
            "not performed or verified by the receipt",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, THREAT_MODEL)

    def test_browser_array_and_matrix_scope_matches_support_matrix(self):
        for operation in (
            "core.f64a.dot", "core.f64m.transpose", "core.f64m.matmul",
        ):
            with self.subTest(operation=operation):
                self.assertIn(operation, THREAT_MODEL)
                self.assertIn(operation, SUPPORT_MATRIX)
        self.assertIn("20,000,000", THREAT_MODEL)
        self.assertIn("Track S statistical operations remain unsupported", THREAT_MODEL)


if __name__ == "__main__":
    unittest.main()
