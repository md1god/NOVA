import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "design" / "memory-model-decision.md"


class MemoryModelDecisionU31Test(unittest.TestCase):
    def test_decision_doc_exists_and_names_all_candidates(self):
        self.assertTrue(DOC.exists(), "U3-1 decision doc must exist")
        text = DOC.read_text(encoding="utf-8")
        for needle in [
            "ownership",
            "borrowing",
            "region",
            "reference counting",
            "tracing GC",
            "D-U3-1",
        ]:
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), text.lower())

    def test_decision_doc_contains_required_sections(self):
        text = DOC.read_text(encoding="utf-8")
        required = [
            "## Context",
            "## Candidates compared",
            "## Decision",
            "## Implications for U3-2",
            "## Limits / not decided",
            "## Evidence",
        ]
        for section in required:
            with self.subTest(section=section):
                self.assertIn(section, text)

    def test_decision_doc_states_deterministic_core_direction(self):
        text = DOC.read_text(encoding="utf-8")
        lower = text.lower()
        # Core direction must be explicit and exclude tracing GC from core semantics.
        self.assertIn("ownership", lower)
        self.assertIn("explicit borrowing", lower)
        self.assertIn("scoped regions", lower)
        self.assertIn("excluded from core semantics", lower)
        self.assertIn("deterministic", lower)

    def test_decision_doc_disambiguates_control_flow_regions(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("core.region.if", text)
        self.assertIn("control-flow", text.lower())


if __name__ == "__main__":
    unittest.main()
