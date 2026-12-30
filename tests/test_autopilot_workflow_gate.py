"""Autopilot runs hourly, manually, and on an explicit full-batch push."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AutopilotWorkflowGateTests(unittest.TestCase):
    def test_hourly_schedule_and_manual_dispatch_are_not_blocked_by_repo_variables(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("Validate Codex CLI subscription auth", workflow)
        self.assertIn("CODEX_AUTH_JSON is not configured", workflow)
        self.assertIn("CODEX_AUTH_JSON: ${{ secrets.CODEX_AUTH_JSON }}", workflow)
        self.assertNotIn("secrets.OPENAI_API_KEY", workflow)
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
        # Chain only after a successful run that moved main to an auto( commit.
        self.assertIn("Record main SHA before autopilot", workflow)
        self.assertIn("steps.before.outputs.sha_before", workflow)
        self.assertIn("Continue autopilot if this run merged an auto commit", workflow)
        self.assertIn("if: ${{ success() }}", workflow)
        self.assertIn("git fetch origin main --quiet", workflow)
        self.assertIn("grep -q '^auto('", workflow)
        self.assertIn("gh workflow run autopilot.yml", workflow)
        self.assertIn("cron: '0 * * * *'", workflow)
        self.assertIn("if: ${{ github.ref == 'refs/heads/main' }}", workflow)

    def test_explicit_full_batch_push_preempts_stale_autopilot_but_schedule_does_not(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        # Only a deliberate push of this batch manifest cancels a prior run.
        self.assertIn('paths:\n      - "tools/autopilot-batches/2026-12-30.json"\n      - ".github/workflows/autopilot.yml"', workflow)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'push' }}", workflow)
        self.assertIn('default: "300"', workflow)
        self.assertIn("python tools/autopilot.py --ci dispatch --workers 6 --reviews 2", workflow)

    def test_stale_test_janitor_never_cancels_autopilot_runs(self):
        workflow = (ROOT / ".github" / "workflows" / "drain-stale-tests.yml").read_text(encoding="utf-8")
        self.assertIn('workflow_id: "tests.yml"', workflow)
        self.assertNotIn('workflow_id: "autopilot.yml"', workflow)
        self.assertNotIn("staleAutopilot", workflow)
        self.assertIn("currentShaHasUsableRun", workflow)
        self.assertIn('run.head_sha !== currentMainSha', workflow)
        self.assertIn("github.rest.actions.cancelWorkflowRun", workflow)

        # The janitor is restricted to tests.yml. Autopilot's own cancellation
        # policy is separate: only a deliberate batch-manifest push preempts it.
        autopilot = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'push' }}", autopilot)
        self.assertIn('default: "300"', autopilot)


if __name__ == "__main__":
    unittest.main()
