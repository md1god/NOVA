"""An author never counts as its own reviewer, and a missing reviewer does not stop the work."""
import unittest

import test_autopilot


class SingleModelReview(unittest.TestCase):
    def setUp(self):
        self.case = test_autopilot.AutopilotTests("test_good_change_is_merged_without_a_human")
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_single_model_merges_marked_as_unreviewed(self):
        auto, messages = self.case.autopilot(max_attempts=1), []
        auto.log = messages.append
        auto.models.names = ["a/one"]
        state = auto.run_all()
        self.assertEqual(state["T1"]["status"], "done")
        self.assertIn("without independent review", "".join(messages))
        subject = self.case.git(self.case.root, "--git-dir", str(self.case.origin), "log", "-1", "--format=%s", "main")
        self.assertIn("[unreviewed]", subject)

    def test_reviewed_change_is_not_marked(self):
        self.case.autopilot().run_all()
        subject = self.case.git(self.case.root, "--git-dir", str(self.case.origin), "log", "-1", "--format=%s", "main")
        self.assertNotIn("[unreviewed]", subject)
