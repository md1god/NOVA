import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LibraryGovernancePolicyTests(unittest.TestCase):
    def test_policy_has_review_maintenance_deprecation(self):
        text = (ROOT / "docs/policies/library-governance.md").read_text(encoding="utf-8")
        for marker in [
            "# Library review, maintenance, and deprecation policy (U5-5)",
            "## 1. Review requirements",
            "## 2. Maintenance",
            "## 3. Deprecation",
            "Minimum merge evidence",
            "regression test",
            "Deprecation requires",
            "Minimum window",
        ]:
            self.assertIn(marker, text)
        self.assertIn("tools/nova_sbom.py", text)
        self.assertIn("docs/policies/contribution-rfc-evidence.md", text)


if __name__ == "__main__":
    unittest.main()
