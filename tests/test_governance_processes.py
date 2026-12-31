import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOVERNANCE = ROOT / "docs" / "standards" / "governance.md"
SECURITY = ROOT / "docs" / "standards" / "security-response.md"
SPECS = ROOT / "docs" / "standards" / "specifications.md"
DECISIONS = ROOT / "docs" / "DECISION_REGISTER.md"


class GovernanceDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gov = GOVERNANCE.read_text(encoding="utf-8")
        cls.sec = SECURITY.read_text(encoding="utf-8")

    def test_documents_exist_and_link_to_each_other(self):
        self.assertTrue(GOVERNANCE.exists())
        self.assertTrue(SECURITY.exists())
        self.assertTrue(SPECS.exists())
        self.assertTrue(DECISIONS.exists())
        self.assertIn("[`specifications.md`](specifications.md)", self.gov)
        self.assertIn("[`security-response.md`](security-response.md)", self.gov)
        self.assertIn("[`governance.md`](governance.md)", self.sec)
        self.assertIn("docs/DECISION_REGISTER.md", self.gov)
        self.assertIn("docs/changes/", self.gov)

    def test_versioning_rules_are_concrete(self):
        for needle in (
            "nova.<family>/<major>.<minor>",
            "**Patch (editorial):**",
            "**Minor:**",
            "**Major:**",
            "MUST NOT be redefined in place",
            "reported as `unsupported`",
            "canonical bytes, digest preimages",
            "not signatures, authentication, authorship",
        ):
            self.assertIn(needle, self.gov, needle)
        self.assertIn("closed records", self.gov)
        self.assertIn("unknown fields", self.gov)
        self.assertIn("error code", self.gov.lower())

    def test_maturity_lifecycle_is_complete(self):
        for level in ("draft", "candidate", "stable", "deprecated", "retired"):
            self.assertIn(f"| `{level}` |", self.gov, level)
        self.assertIn("| `retired` | No longer accepted; MUST fail closed |", self.gov)
        self.assertIn("Two independent implementations are an explicit goal", self.gov)

    def test_deprecation_windows_and_removal_rules(self):
        self.assertIn("**90 days and two minor releases", self.gov)
        self.assertIn("remains accepted", self.gov)
        self.assertIn("replacement", self.gov)
        self.assertIn("deprecation notice", self.gov)
        self.assertIn("Removal happens only in a new major version", self.gov)
        self.assertIn("fails closed", self.gov)
        self.assertIn("Security-critical removal", self.gov)
        self.assertIn("shortened only with a published advisory", self.gov)
        for needle in (
            "docs/standards/specifications.md",
            "tests/test_public_spec_coverage.py",
            "tools/diff_guard.py",
            "schemas/",
            "docs/changes/",
            "STATUS: complete",
        ):
            self.assertIn(needle, self.gov, needle)

    def test_rfc_process_has_all_states_and_required_sections(self):
        for state in (
            "proposed",
            "accepted",
            "implemented",
            "rejected",
            "withdrawn",
            "superseded",
        ):
            self.assertIn(f"| `{state}` |", self.gov, state)
        for section in (
            "**Summary**",
            "**Motivation**",
            "**Specification**",
            "**Compatibility**",
            "**Security and privacy**",
            "**Alternatives considered**",
            "**Conformance and test plan**",
            "**Unresolved questions**",
        ):
            self.assertIn(section, self.gov, section)
        self.assertIn("docs/rfcs/RFC-NNNN-short-name.md", self.gov)
        self.assertIn("docs/RFC-CONTROL-FLOW-001.md", self.gov)
        self.assertIn("no unresolved blocking objection", self.gov)
        self.assertIn("MUST cite the RFC", self.gov)

    def test_governance_preserves_project_safety_rules(self):
        for needle in (
            "MUST NOT edit tests, specs, or expected values to hide a failure",
            "Protected normative inputs (`spec/`, `docs/spec/`, `docs/standards/`,",
            "`.github/`) change only through an explicit reviewed pull request",
            "STATUS: complete",
            "`STATUS: complete` only with that evidence",
        ):
            self.assertIn(needle, self.gov, needle)

    def test_security_response_tiers_and_targets(self):
        self.assertIn("GitHub private vulnerability reporting", self.sec)
        self.assertIn("no bug bounty or payment is offered", self.sec)
        for severity in ("Critical", "High", "Medium", "Low"):
            self.assertRegex(
                self.sec,
                rf"\|\s*{severity}\s*\|[^\n]+\|\s*[1-5] business days?\s*\|",
            )
        rows = {}
        for line in self.sec.splitlines():
            match = re.match(
                r"\|\s*(Critical|High|Medium|Low)\s*\|[^|]+\|([^|]+)\|([^|]+)\|([^|]+)\|",
                line,
            )
            if match:
                rows[match.group(1)] = tuple(part.strip() for part in match.groups()[1:])
        self.assertEqual(set(rows), {"Critical", "High", "Medium", "Low"})
        self.assertEqual(rows["Critical"], ("1 business day", "3 business days", "7 calendar days"))
        self.assertEqual(rows["High"], ("3 business days", "10 business days", "30 calendar days"))
        self.assertEqual(rows["Medium"], ("3 business days", "10 business days", "90 calendar days"))
        self.assertEqual(rows["Low"], ("5 business days", "15 business days", "Next scheduled release"))
        self.assertIn("Out-of-scope reports include", self.sec)
        self.assertIn("documented non-claims", self.sec)

    def test_security_disclosure_and_secret_rules(self):
        for needle in (
            "without vulnerability details",
            "Never send secrets in a report",
            "redact API keys, tokens, cookies, and private keys",
            "rotate it immediately",
            "do not paste the value",
            "**90 days after the",
            "may be shortened",
            "for active exploitation or extended by mutual agreement",
            "GitHub Security Advisory",
            "affected and fixed versions",
            "Post-incident review",
            "MUST NOT be committed to the repository",
            "passed as command-line arguments where they appear in",
            "rotate it first",
            "never disabled",
            "Safe harbor",
            "stop once you have demonstrated impact",
        ):
            self.assertIn(needle, self.sec, needle)

    def test_documents_have_no_unfilled_placeholders(self):
        for text in (self.gov, self.sec):
            self.assertNotRegex(text, r"\b(TODO|TBD|FIXME|XXX)\b")
            self.assertNotIn("security@example", text)
            self.assertNotIn("user@example", text)
            self.assertIn("2026-12-31", text)
            self.assertIn("v0.1", text)


if __name__ == "__main__":
    unittest.main()
