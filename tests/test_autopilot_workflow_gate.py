"""External-provider autopilot must remain explicitly opt-in."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OPT_IN = "vars.NOVA_AUTOPILOT_ENABLED == 'true'"


class AutopilotWorkflowGateTests(unittest.TestCase):
    def test_external_provider_requires_manual_boolean_and_repository_opt_in(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn(OPT_IN, workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("enable_external_provider:", workflow)
        self.assertIn("type: boolean", workflow)
        self.assertIn("default: false", workflow)
        self.assertIn("inputs.enable_external_provider == true", workflow)
        self.assertNotIn("schedule:", workflow)

    def test_main_ci_does_not_dispatch_external_provider_autopilot(self):
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        self.assertNotIn("  trigger-autopilot:", workflow)


if __name__ == "__main__":
    unittest.main()
