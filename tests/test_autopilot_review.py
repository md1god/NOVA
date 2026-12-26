"""Nothing is merged without an approval from a model other than the author."""
import unittest

import test_autopilot

pilot = test_autopilot.pilot


class IndependentReview(unittest.TestCase):
    def setUp(self):
        self.case = test_autopilot.AutopilotTests("test_good_change_is_merged_without_a_human")
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.now, self.messages = [0], []

    def autopilot(self, names, resting=0, **options):
        auto = self.case.autopilot(**options)
        auto.models = pilot.Models(names, clock=lambda: self.now[0])
        if resting:
            auto.models.rest("b/two", resting)
            auto.models.rest("c/three", resting)
        auto.log = self.messages.append
        auto.sleep = lambda seconds: self.now.__setitem__(0, self.now[0] + seconds)
        return auto

    def assert_not_merged_and_not_retried(self, state):
        self.assertEqual(state["T1"]["status"], "ready")
        self.assertEqual(self.case.remote_file("src/lane.py"), "VALUE = 1\n")
        self.assertEqual(sum("attempt " in message for message in self.messages), 1)

    def test_a_single_model_never_merges_its_own_change(self):
        self.assert_not_merged_and_not_retried(self.autopilot(["a/one"]).run_all())

    def test_waits_for_a_resting_reviewer(self):
        state = self.autopilot(["a/one", "b/two", "c/three"], resting=600).run_all()
        self.assertEqual(state["T1"]["status"], "done")
        self.assertGreaterEqual(self.now[0], 600)

    def test_defers_when_no_reviewer_returns_in_time(self):
        auto = self.autopilot(["a/one", "b/two", "c/three"], resting=3600, max_minutes=1)
        self.assert_not_merged_and_not_retried(auto.run_all())


if __name__ == "__main__":
    unittest.main()
