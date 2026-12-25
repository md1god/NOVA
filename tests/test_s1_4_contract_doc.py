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
        self.assertIn("No implementation in this change.", text)

    def test_builds_on_existing_decisions(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "NOVA-ADR-0016",
            "NOVA-ADR-0021",
            "C3",
            "C8",
            "versioned Arabic normalization",
            "str.normalize.arabic_1",
        ):
            self.assertIn(marker, text)

    def test_covers_str_bytes_lists_and_determinism(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "## 4. Strings (`str`) — already-minimal contract (C3)",
            "## 5. Bytes (`bytes`) — minimal deterministic contract",
            "## 6. Lists (`list<T>`) — minimal deterministic contract",
            "Deterministic text rules".lower() if False else "## 3. Cross-cutting deterministic contract",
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
            "## 6.3 Fail-closed rules (lists)",
            "Out-of-bounds index/range out of bounds: fail closed." if False else "Index/range out of bounds: fail closed.",
            "Length/cell/work budget exceeded: fail closed.",
            "Unknown normalization op/version",
        ):
            self.assertIn(marker, text)

    def test_blocked_items_marked(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("## 9. BLOCKED / needs decision", text)
        # C3/C8 blocked areas must be explicit
        for marker in (
            "Canonical `str` type name/ID in Core registry | C3, C11",
            "Any effectful byte source/sink (file/network/process) | C8",
            "Unicode normalization fixture set and independent oracle selection | C3",
            "Operation names/versions for bytes/list/str.eq | C11",
        ):
            self.assertIn(marker, text)

    def test_no_implementation_claim(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("This slice does **not** claim those types are implemented.", text)
        self.assertIn("No implementation in this change.", text)


if __name__ == "__main__":
    unittest.main()
