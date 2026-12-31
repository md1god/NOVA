import unittest
from pathlib import Path

from nova.hardware import default_proposals, ExtensionProposal


class HardwareExtensionTests(unittest.TestCase):
    def test_default_proposals_validate(self):
        props = default_proposals()
        self.assertGreaterEqual(len(props), 4)
        names = [p.name for p in props]
        self.assertIn("nova.ext.i32.checked_alu", names)
        for p in props:
            p.validate()
            self.assertTrue(p.optional)
            self.assertTrue(p.requires_fallback)

    def test_invalid_proposal_rejected(self):
        with self.assertRaises(ValueError):
            ExtensionProposal(name="bad", ops=("core.i32.add.checked",)).validate()
        with self.assertRaises(ValueError):
            ExtensionProposal(name="nova.ext.x", ops=(), optional=True).validate()
        with self.assertRaises(ValueError):
            ExtensionProposal(name="nova.ext.x", ops=("core.i32.add.checked",), optional=False).validate()

    def test_doc_exists_and_mentions_grounding(self):
        doc = Path("docs/hardware/instruction-proposals.md").read_text(encoding="utf-8")
        self.assertIn("U17-1", doc)
        self.assertIn("fallback", doc.lower())
        self.assertIn("nova.ext.i32.checked_alu", doc)


if __name__ == "__main__":
    unittest.main()
