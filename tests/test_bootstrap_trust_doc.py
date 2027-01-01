import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BootstrapTrustDocTests(unittest.TestCase):
    def test_doc_covers_scope_trust_and_limits(self):
        text = (ROOT / "docs" / "BOOTSTRAP-TRUST.md").read_text(encoding="utf-8")
        for marker in (
            "# BOOTSTRAP TRUST",
            "## Scope (verified)",
            "## What this proves",
            "## What is still trusted / not proven",
            "Host toolchains are trusted",
            "No self-hosted NOVA compiler compiling itself",
            "## Evidence",
        ):
            self.assertIn(marker, text)
        for rel in (
            "tests/test_bootstrap_integration.py",
            "tests/test_bootstrap_rebuild.py",
            "tests/test_bootstrap_reproducibility.py",
        ):
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
