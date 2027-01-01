import json, unittest
from pathlib import Path
from nova.ecosystem import validate_package_index

ROOT = Path(__file__).resolve().parents[1]

class EcosystemTests(unittest.TestCase):
    def test_validate_index(self):
        ok = [{"name":"nova-science","version":"0.1.0","repo":"local","license":"MIT","owner":"nova","support":"experimental"}]
        self.assertEqual(validate_package_index(ok), [])
        bad = validate_package_index([{"name":"x"}])
        self.assertTrue(bad)

    def test_local_packages_have_manifests(self):
        # real local ecosystem manifests
        for name in ["science","engineering"]:
            m = json.loads((ROOT/"packages"/name/"nova.package.json").read_text())
            self.assertEqual(m["name"], f"nova-{name}")
            self.assertIn("modules", m)

if __name__ == "__main__":
    unittest.main()
