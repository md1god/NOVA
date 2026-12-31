import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "docs" / "standards" / "specifications.md"
ABI = ROOT / "docs" / "standards" / "abi.md"


class PublicSpecificationIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = SPECS.read_text(encoding="utf-8")
        cls.abi = ABI.read_text(encoding="utf-8")

    def test_documents_exist_and_cover_required_contract_areas(self):
        self.assertTrue(SPECS.exists())
        self.assertTrue(ABI.exists())
        for needle in (
            "nova.graph/0.1",
            "nova.receipt/0.1",
            "nova.receipt/0.2",
            "nova.receipt/0.3",
            "nova.proof-artifact/0.1",
            "nova.agent-envelope/0.1",
            "nova.agent-operation-discovery/0.1",
            "nova.agent-capabilities/0.1",
            "nova.package-manifest/0.1",
            "nova.package-lock/0.1",
            "Versioning and compatibility",
            "Known implementation gaps",
            "MUST NOT",
            "unsupported",
        ):
            self.assertIn(needle, self.specs, needle)

    def test_every_contract_document_under_docs_spec_is_published(self):
        referenced = set(re.findall(r"docs/spec/[A-Za-z0-9_.-]+\.md", self.specs))
        actual = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "docs" / "spec").glob("*.md")
        }
        self.assertTrue(actual)
        self.assertEqual(actual - referenced, set())

    def test_referenced_core_paths_exist(self):
        paths = [
            "docs/NOVA-LANGUAGE.md",
            "spec/NOVA-IR-v0.1.md",
            "docs/DECISION_REGISTER.md",
            "docs/operation-passports.json",
            "docs/support-matrix.md",
            "src/nova/errors.py",
            "src/nova/receipt.py",
            "src/nova/proof_artifact.py",
            "src/nova/agent_protocol.py",
            "src/nova/archive.py",
            "src/nova/tensor.py",
            "schemas/agent",
            "native/c/nova_abi.h",
            "native/c/nova_abi.c",
            "src/nova/ffi/c_abi.py",
            "tests/test_ffi_c.py",
            "tools/generate_support_matrix.py",
        ]
        for relative in paths:
            self.assertTrue((ROOT / relative).exists(), relative)

    def test_c_abi_summary_covers_every_public_header_symbol_and_status(self):
        header = (ROOT / "native" / "c" / "nova_abi.h").read_text(encoding="utf-8")
        symbols = sorted(set(re.findall(r"\b(nova_[a-z0-9_]+)\s*\(", header)))
        self.assertEqual(
            symbols,
            [
                "nova_abi_version",
                "nova_i32_add_checked",
                "nova_i32_div_checked",
                "nova_u64_add_checked",
                "nova_u64_sub_checked",
            ],
        )
        for symbol in symbols:
            self.assertIn(symbol, self.abi, symbol)
        statuses = dict(re.findall(r"#define\s+(NOVA_STATUS_[A-Z_]+)\s+UINT32_C\((\d+)\)", header))
        self.assertEqual(
            statuses,
            {
                "NOVA_STATUS_OK": "0",
                "NOVA_STATUS_INVALID_ARGUMENT": "1",
                "NOVA_STATUS_OVERFLOW": "2",
                "NOVA_STATUS_DIVIDE_BY_ZERO": "3",
                "NOVA_STATUS_UNDERFLOW": "4",
            },
        )
        for name, value in statuses.items():
            self.assertIn(f"`{name}`", self.abi)
            self.assertRegex(self.abi, rf"\|\s*{value}\s*\|\s*`{name}`\s*\|")
        self.assertIn("(major << 16) | minor", self.abi)
        self.assertIn("MUST NOT", self.abi)

    def test_maturity_boundaries_and_non_claims_are_explicit(self):
        specs_lower = self.specs.lower()
        abi_lower = self.abi.lower()
        for needle in ("draft", "partial", "not frozen", "not a claim"):
            self.assertIn(needle, specs_lower, needle)
        self.assertIn("not a proof checker", abi_lower)
        self.assertIn("no stable native abi", abi_lower)
        self.assertIn("no package", specs_lower)
        self.assertIn("no transport", specs_lower)
        self.assertIn("not a proof checker", specs_lower)
        self.assertIn("hmac-sha256", specs_lower)

    def test_package_contract_names_required_fields_and_failure_rules(self):
        for field in (
            "format",
            "name",
            "version",
            "dependencies",
            "contentDigest",
            "root",
            "packages",
            "digest",
        ):
            self.assertIn(f"`{field}`", self.specs, field)
        for rule in (
            "missing digests",
            "duplicate package identities",
            "version conflicts",
            "digest mismatch",
            "offline-cache absence",
        ):
            self.assertIn(rule, self.specs, rule)

    def test_public_documents_are_linked_from_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("docs/standards/specifications.md", readme)
        self.assertIn("docs/standards/abi.md", readme)


if __name__ == "__main__":
    unittest.main()
