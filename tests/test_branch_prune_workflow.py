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

    def test_open_pull_requests_and_ref_races_are_rechecked(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('state: "open"', workflow)
        self.assertIn("latestOpen.some(pr =>", workflow)
        self.assertIn("confirmed.commit.sha !== observedSha", workflow)
        self.assertIn("github.rest.git.deleteRef", workflow)


if __name__ == "__main__":
    unittest.main()
