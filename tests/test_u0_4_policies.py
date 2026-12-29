import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class U04PolicyDocsTests(unittest.TestCase):
    def test_release_versioning_policy_exists_and_covers_required_topics(self):
        text = read("docs/policies/release-versioning.md")
        for needle in [
            "# Release and versioning policy",
            "0.1.0",
            "Semantic Versioning 2.0.0",
            "0.y.z (current stage)",
            "breaking changes",
            "Release gates",
            "Conformance",
            "No fake evidence",
            "Human accountability",
            "Release artifact contents",
            "Compatibility and deprecation",
            "Format and schema evolution",
            "Unknown operation IDs/versions/fields/types/effects must not be guessed or silently ignored.",
            "Rollback and correction",
            "FINDINGS.md",
        ]:
            self.assertIn(needle, text)

    def test_contribution_rfc_evidence_policy_exists_and_covers_required_topics(self):
        text = read("docs/policies/contribution-rfc-evidence.md")
        for needle in [
            "# Contribution, RFC, and evidence policy",
            "Contribution rules",
            "Do not weaken, skip, delete, or silently loosen tests",
            "Never add secrets",
            "RFC policy",
            "When an RFC is required",
            "Required RFC sections",
            "RFC lifecycle",
            "accepted-experimental",
            "Evidence policy",
            "Evidence before claims",
            "FINDINGS.md",
            "No fake evidence / blockers",
            "mark STATUS as `partial`",
            "A receipt or passing run is reproducibility/execution evidence, not proof of scientific truth",
        ]:
            self.assertIn(needle, text)

    def test_policies_are_linked_from_docs_index_surfaces(self):
        # The task requires the policy docs; this ensures they are discoverable from
        # the repo's main human entry points updated by this change.
        readme = read("README.md")
        findings = read("FINDINGS.md")
        self.assertIn("docs/policies/release-versioning.md", readme)
        self.assertIn("docs/policies/contribution-rfc-evidence.md", readme)
        self.assertIn("U0-4", findings)


if __name__ == "__main__":
    unittest.main()

