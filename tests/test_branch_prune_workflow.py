"""Merged-branch pruning must prove ancestry and recheck refs before deletion."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "prune-merged-branches.yml"


class MergedBranchPruneWorkflowTests(unittest.TestCase):
    def test_main_workflow_update_runs_cleanup(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("  push:\n    branches: [main]", workflow)
        self.assertIn("github.event_name == 'push'", workflow)
        self.assertIn("'.github/workflows/prune-merged-branches.yml'", workflow)

    def test_changed_branch_is_deleted_only_when_tip_is_ancestor_of_main(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("github.rest.repos.compareCommitsWithBasehead", workflow)
        self.assertIn("basehead: `${defaultBranch}...${branch}`", workflow)
        self.assertIn("comparison.data.ahead_by !== 0", workflow)
        self.assertIn('["behind", "identical"].includes(comparison.data.status)', workflow)

    def test_stale_task_branches_are_scanned_only_on_safe_ancestry_or_equal_tree(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("schedule:", workflow)
        self.assertIn("github.rest.repos.listBranches", workflow)
        self.assertIn("defaultTreeSha", workflow)
        self.assertIn("comparison.data.ahead_by === 0", workflow)
        self.assertIn("protectedLegacyBranches", workflow)
        self.assertIn("feat/nova-orchestrator-2026-12-25", workflow)

    def test_stale_branch_deletion_rechecks_open_pr_and_head(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("latestOpen.some(pr =>", workflow)
        self.assertIn("confirmed.commit.sha !== observedSha", workflow)
        self.assertIn("confirmed.protected", workflow)

    def test_merged_and_stale_cleanup_preserve_protected_branches(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("if (current.protected)", workflow)
        self.assertIn("confirmed.commit.sha !== observedSha || confirmed.protected", workflow)
        self.assertIn('["Protected branches preserved", String(preservedProtected)]', workflow)

    def test_merged_pr_cleanup_checks_protection_before_delete(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        merged = workflow.split("for (const [branch, candidate] of candidates)", 1)[1]
        merged = merged.split("// Also prune stale work branches", 1)[0]
        self.assertLess(
            merged.index("if (current.protected)"),
            merged.index("github.rest.git.deleteRef"),
        )
        self.assertIn("confirmed.commit.sha !== observedSha || confirmed.protected", merged)
        self.assertIn("preservedProtected++", merged)
        self.assertIn('["Protected branches preserved", String(preservedProtected)]', workflow)

    def test_open_pull_requests_and_ref_races_are_rechecked(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('state: "open"', workflow)
        self.assertIn("latestOpen.some(pr =>", workflow)
        self.assertIn("confirmed.commit.sha !== observedSha", workflow)
        self.assertIn("github.rest.git.deleteRef", workflow)


if __name__ == "__main__":
    unittest.main()
