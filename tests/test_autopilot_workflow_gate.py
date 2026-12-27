"""External-provider autopilot must remain explicitly opt-in."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OPT_IN = "vars.NOVA_AUTOPILOT_ENABLED == 'true'"


class AutopilotWorkflowGateTests(unittest.TestCase):
    def test_scheduled_and_manual_autopilot_job_requires_repository_opt_in(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn(OPT_IN, workflow)
        self.assertIn("schedule:", workflow)
        self.assertIn("workflow_dispatch:", workflow)

    def test_main_ci_dispatch_requires_the_same_explicit_opt_in(self):
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        trigger = workflow.split("  trigger-autopilot:", 1)[1]
        self.assertIn(OPT_IN, trigger)
        self.assertIn("needs.test.result == 'success'", trigger)
        self.assertIn("needs.deploy.result == 'success'", trigger)


if __name__ == "__main__":
    unittest.main()
