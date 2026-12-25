import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "spec" / "s3-2-file-audio-capability-contract.md"


class S32FileAudioCapabilityContractDocTests(unittest.TestCase):
    def test_doc_exists_and_scoped(self):
        self.assertTrue(DOC.exists(), f"missing spec doc: {DOC}")
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("# S3-2 Contract Spec: Capability-Gated `File.Read` / `Audio.Read`", text)
        self.assertIn("spec-first only", text.lower())
        self.assertIn("No implementation in this change.", text)

    def test_grounded_in_c8_and_c9(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "NOVA-ADR-0021 (C8",
            "NOVA-ADR-0022 (C9",
            "## 3. Grounding: C8 authority lifecycle (ADR-0021)",
            "## 4. Grounding: C9 resources/cancellation (ADR-0022)",
            "scope, expiry, revocation, delegation rules, ordering, and partial-effect reporting",
            "safe cancellation points",
        ):
            self.assertIn(marker, text)

    def test_fail_closed_and_no_ambient_access(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "No ambient access",
            "Declaration is not authority",
            "Missing/mismatched/revoked/expired/out-of-scope capability: reject.",
            "Unknown op/version/type/field: reject.",
            "fail closed",
            "No silent fallback to broader scope.",
        ):
            self.assertIn(marker, text)

    def test_deterministic_boundary_and_resource_limits(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "## 5. Deterministic boundary",
            "Environment-dependent / nondeterministic boundary",
            "must not be labeled fully deterministic",
            "Bounded reads.",
            "No unbounded buffering.",
            "Resource cleanup.",
            "Cancellation is checked before starting a read",
        ):
            self.assertIn(marker, text)

    def test_dependencies_and_blockers_marked(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "## 10. BLOCKED / implementation dependencies",
            "`bytes` type/runtime representation | BLOCKED / dep",
            "Runtime handle/resource object model | BLOCKED",
            "C8 grant scope/expiry/revocation wire format | BLOCKED",
            "C9 cancellation/timeout contract surface | BLOCKED",
            "S1-4 bytes contract is spec-only",
            "String/path scope model | BLOCKED",
        ):
            self.assertIn(marker, text)

    def test_review_fixups_ordering_c7_c3_metadata_delegation(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            # Ordering criterion aligned with runtime effect-kind ordering.
            "same declared effect kind within a graph",
            "explicit dependency ordering edge/chain",
            '"Same capability" or "same resource/scope" is not by itself the runtime conflict criterion today',
            "C11 registration decisions (BLOCKED)",
            # C7 grounding + concrete representation blocked.
            "### 4.1 Grounding: C7 external-resource handle lifetime/cleanup (ADR-0020)",
            "Use-after-close, use-after-revoke, or use-after-expiry is fail-closed.",
            "Concrete handle/resource representation is BLOCKED/TBD",
            # C3 path wording tightened.
            "must not conflict with C3 string/Unicode rules; C3 does not define path canonicalization",
            # Delegation/widening-prevention representation + audit fields.
            "Delegation/widening-prevention representation and audit fields",
            "grant source, delegated-by, scope/lifetime narrowing proof or constraint, revocation linkage",
            # Result/effect metadata schema/versioning blocked.
            "Result/effect metadata schema/versioning | BLOCKED / TBD",
            "no normative metadata schema is implied by this spec",
        ):
            self.assertIn(marker, text)

    def test_no_overclaims(self):
        text = DOC.read_text(encoding="utf-8")
        for marker in (
            "does **not** implement runtime ops",
            "No claim of sandboxing, kernel isolation, TEE, or side-channel resistance from Core validation alone.",
            "No claim of determinism for environment-dependent reads.",
            "No silent partial success.",
            "This slice does **not** claim File.Read or Audio.Read is implemented.",
        ):
            self.assertIn(marker, text)


if __name__ == "__main__":
    unittest.main()
