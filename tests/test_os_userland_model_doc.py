import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class OsUserlandModelDocTests(unittest.TestCase):
    def test_model_mentions_required_areas(self):
        t = (ROOT/"docs/os/userland-services-model.md").read_text(encoding="utf-8").lower()
        for m in ["userland", "networking", "security model", "system services", "capability", "deny-by-default", "missing for completion"]:
            self.assertIn(m, t)

if __name__ == "__main__":
    unittest.main()
