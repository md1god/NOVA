import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "S0-3-NAMING-AUDIT.md"


class S03NamingAuditDocTests(unittest.TestCase):
    def test_audit_doc_exists_and_has_required_sections(self):
        self.assertTrue(AUDIT.exists(), "docs/S0-3-NAMING-AUDIT.md must exist")
        text = AUDIT.read_text(encoding="utf-8")
        for marker in [
            "# S0-3 Naming / Status Definitions Audit",
            "## Findings (contradictions / ambiguities)",
            "## Proposed normalized definitions (summary)",
            "## Unresolved / needs decision (BLOCKED)",
            "F1",
            "F2",
            "F3",
            "F4",
            "F5",
            "F6",
        ]:
            self.assertIn(marker, text)

    def test_audit_mentions_governing_sources_and_key_conflicts(self):
        text = AUDIT.read_text(encoding="utf-8")
        for marker in [
            "docs/ROADMAP-UNIVERSAL.md",
            "docs/roadmap.md",
            "docs/ROADMAP-PROGRESS.md",
            "docs/PARALLEL-EXECUTION-PLAN.md",
            "docs/PARALLEL-EXECUTION-STATUS.json",
            "docs/FEATURE-STATUS.json",
            "Verifiable discovery (new focus)",
            "DONE/IN_PROGRESS/READY/BLOCKED",
            "queued | researching | prototyping | implementing | blocked | in_review | accepted | complete",
            "implemented | partial | proposed | unsupported",
        ]:
            self.assertIn(marker, text)
        self.assertTrue(
            ("Stage 0-18" in text) or ("Stage 0–18" in text),
            "audit must mention canonical Stage 0-18 range",
        )

    def test_audit_does_not_claim_shared_ledger_edits(self):
        text = AUDIT.read_text(encoding="utf-8")
        self.assertIn("No edits to `docs/ROADMAP-PROGRESS.md`", text)
        self.assertIn("No merge.", text.lower() if False else text)
        # Explicit non-action
        self.assertIn("No edits to `docs/ROADMAP-PROGRESS.md`, `docs/roadmap.md`, README files.", text)


if __name__ == "__main__":
    unittest.main()
