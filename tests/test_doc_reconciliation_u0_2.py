import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class RoadmapReconciliationU02Tests(unittest.TestCase):
    def test_support_matrix_track_s_browser_row_reconciled(self):
        text = (ROOT / "docs/support-matrix.md").read_text(encoding="utf-8")
        # Old contradiction: row claimed power/MDE unsupported while S2-5 browser parity shipped.
        self.assertNotIn("permutation/bootstrap/scan/power/MDE unsupported", text)
        self.assertIn("bounded seeded `power.two_proportion`/`mde.two_proportion`", text)
        self.assertIn("PRNG-dependent permutation/bootstrap/scan remain unsupported", text)

    def test_legacy_roadmap_reconciled(self):
        text = (ROOT / "docs/roadmap.md").read_text(encoding="utf-8")
        self.assertNotIn("NOVA-side reader not implemented.", text)
        self.assertIn("Immediate next milestone (historical; completed/superseded)", text)
        self.assertIn("nova.obs.read_archive", text)

    def test_u02_owned_artifacts_exist(self):
        self.assertTrue((ROOT / "docs/audit/roadmap-reconciliation.md").exists())
        self.assertTrue((ROOT / "docs/changes/U0-2.md").exists())


if __name__ == "__main__":
    unittest.main()
