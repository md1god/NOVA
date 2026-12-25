import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "spec" / "s1-4-collections-text-contract.md"


class S14CollectionsTextContractDocTests(unittest.TestCase):
    def test_doc_exists_and_is_scoped(self):
        self.assertTrue(DOC.exists(), f"missing spec doc: {DOC}")
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("# S1-4 Contract Spec: Lists, Strings, Bytes (Deterministic Text)", text)
        self.assertIn("contract/spec-first only", text.lower())
        self.assertIn("No bytes/list implementation in this change.", text)

    def test_builds_on_existing_decisions_and_records_str_baseline(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "NOVA-ADR-0016",
            "NOVA-ADR-0021",
            "C3",
            "C8",
            "versioned Arabic normalization",
            "core.str.normalize_arabic.arabic_1",
            "core.str.eq",
            "ARABIC_NORMALIZATION_FORM='arabic_1'",
        ):
            self.assertIn(marker, text)

    def test_covers_str_bytes_lists_and_determinism(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "## 4. Strings (`str`) - implemented minimal baseline (C3/S1-2)",
            "## 5. Bytes (`bytes`) - proposed minimal deterministic contract",
            "## 6. Lists (`list<T>`) - proposed minimal deterministic contract",
            "## 3. Cross-cutting deterministic contract",
            "immutable",
            "No silent coercion",
            "Fail closed",
        ):
            self.assertIn(marker, text)

    def test_fail_closed_rules_are_explicit(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "## 4.4 Fail-closed rules (strings)",
            "## 5.4 Fail-closed rules (bytes)",
            "## 6.4 Fail-closed rules (lists)",
            "Index/range out of bounds: fail closed.",
            "Length/cell budget exceeded: fail closed.",
            "Unknown normalization op/version",
        ):
            self.assertIn(marker, text)

    def test_blocked_items_marked(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("## 7. BLOCKED decisions (must not be guessed)", text)
        for marker in (
            "Operation names/versions for bytes/list candidate ops",
            "Any effectful byte source/sink (`File.Read`/`Audio.Read` payload as bytes)",
            "`list<T>` generic parameter syntax and type-checking rules",
            "C11 registry naming/compatibility decision",
        ):
            self.assertIn(marker, text)

    def test_no_runtime_implementation_claim_for_bytes_list(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("does **not** claim `bytes`/`list<T>` or broader string operations are implemented.", text)
        self.assertIn("No bytes/list implementation in this change.", text)
        self.assertIn("No bytes op names are registered in runtime.", text)
        self.assertIn("No list op names are registered in runtime.", text)


if __name__ == "__main__":
    unittest.main()
