import json
from pathlib import Path
import unittest

import nova.core as core


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "formal" / "core-semantics.md"


def _norm(text: str) -> str:
    return " ".join(text.lower().replace("**", "").replace("`", "").split())


class FormalSemanticsDocTest(unittest.TestCase):
    def test_doc_exists_and_has_required_sections(self):
        self.assertTrue(DOC.exists(), "docs/formal/core-semantics.md must exist")
        text = DOC.read_text(encoding="utf-8")
        required = [
            "# Formal semantics for a stable Core subset (U12-5)",
            "## 1. Scope",
            "## 2. Abstract syntax",
            "## 3. Semantic domains",
            "## 4. Typing and input binding",
            "## 5. Evaluation",
            "## 6. Error semantics (fail closed)",
            "## 7. Determinism",
            "## 8. Budgets and limits",
            "## 9. Soundness boundary / non-claims",
            "## 10. Conformance mapping",
        ]
        for marker in required:
            self.assertIn(marker, text)

    def test_doc_matches_closed_schema_keys(self):
        text = DOC.read_text(encoding="utf-8")
        for key in core.MODULE_KEYS:
            self.assertIn(f"`{key}`", text)
        for key in core.GRAPH_KEYS:
            self.assertIn(f"`{key}`", text)
        for key in core.NODE_KEYS:
            self.assertIn(f"`{key}`", text)
        self.assertIn("duplicate json object keys are invalid", _norm(text))

    def test_doc_matches_type_domains(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("-2^31 <= n <= 2^31 - 1", text)
        self.assertIn("-2^63 <= n <= 2^63 - 1", text)
        self.assertIn("0 <= n <= 2^64 - 1", text)
        self.assertIn("NaN", text)
        self.assertIn("fail-closed", text.lower())
        # ranges in code must match the documented domains
        self.assertEqual(core.INTEGER_RANGES["i32"], (-2**31, 2**31 - 1))
        self.assertEqual(core.INTEGER_RANGES["i64"], (-2**63, 2**63 - 1))
        self.assertEqual(core.INTEGER_RANGES["u64"], (0, 2**64 - 1))

    def test_doc_excludes_effectful_ops_from_pure_subset(self):
        text = DOC.read_text(encoding="utf-8")
        for op in core.OP_EFFECTS:
            self.assertIn(f"`{op}`", text, f"effectful op {op} must be named as excluded/out-of-scope")
        # pure subset claim: select is pure / no effect
        self.assertNotIn("core.bool.select", core.OP_EFFECTS)
        self.assertIn("core.bool.select", text)

    def test_doc_references_real_evidence_paths(self):
        text = DOC.read_text(encoding="utf-8")
        referenced = [
            "tests/test_core.py",
            "tests/test_error_taxonomy.py",
            "tests/test_limits.py",
            "tests/test_conformance.py",
        ]
        for rel in referenced:
            self.assertIn(rel, text)
            self.assertTrue((ROOT / rel).exists(), f"referenced evidence path missing: {rel}")

    def test_doc_states_non_claims(self):
        text = _norm(DOC.read_text(encoding="utf-8"))
        for phrase in [
            "does not claim",
            "no partial graph result",
            "not a truncation",
            "machine-checked proof",
        ]:
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()


