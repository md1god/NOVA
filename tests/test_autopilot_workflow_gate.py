"""Autopilot runs hourly and can also be dispatched manually from main."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class AutopilotWorkflowGateTests(unittest.TestCase):
    def test_hourly_schedule_and_manual_dispatch_are_not_blocked_by_repo_variables(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("Validate Codex CLI subscription auth", workflow)
        self.assertIn("CODEX_AUTH_JSON is not configured", workflow)
        self.assertIn("credential contents were not displayed", workflow)
        self.assertIn("schedule:", workflow)
        self.assertIn("cron: '0 * * * *'", workflow)
        self.assertIn("if: ${{ github.ref == 'refs/heads/main' }}", workflow)
        self.assertNotIn("NOVA_AUTOPILOT_ENABLED", workflow)
        self.assertNotIn("inputs.enable_external_provider", workflow)

    def test_autopilot_has_no_issue_comment_trigger(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertNotIn("issue_comment:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("--reviews 2", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)

    def test_main_ci_does_not_dispatch_external_provider_autopilot(self):
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        self.assertNotIn("  trigger-autopilot:", workflow)

    def test_autopilot_chains_only_when_auto_commit_merged(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        # chain step is at end and only runs after a successful run that moved main to an auto( commit
        self.assertIn("Record main SHA before autopilot", workflow)
        self.assertIn("steps.before.outputs.sha_before", workflow)
        self.assertIn("Continue autopilot if this run merged an auto commit", workflow)
        self.assertIn("if: ${{ success() }}", workflow)
        self.assertIn("git fetch origin main --quiet", workflow)
        self.assertIn("grep -q '^auto('", workflow)
        self.assertIn("gh workflow run autopilot.yml", workflow)
        # still no schedule/trigger/concurrency/if-job changes
        self.assertIn("cron: '0 * * * *'", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertIn("if: ${{ github.ref == 'refs/heads/main' }}", workflow)

    def test_stale_test_janitor_never_cancels_autopilot_runs(self):
        workflow = (ROOT / ".github" / "workflows" / "drain-stale-tests.yml").read_text(encoding="utf-8")
        self.assertIn('workflow_id: "tests.yml"', workflow)
        self.assertNotIn('workflow_id: "autopilot.yml"', workflow)
        self.assertNotIn("staleAutopilot", workflow)
        self.assertIn("currentShaHasUsableRun", workflow)
        self.assertIn('run.head_sha !== currentMainSha', workflow)
        self.assertIn("github.rest.actions.cancelWorkflowRun", workflow)

        autopilot = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn("cancel-in-progress: false", autopilot)
        self.assertIn('default: "300"', autopilot)


if __name__ == "__main__":
    unittest.main()
