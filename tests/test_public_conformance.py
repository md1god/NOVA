import glob
import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "conformance" / "public" / "manifest.json"
README = ROOT / "conformance" / "public" / "README.md"
LICENSE = ROOT / "LICENSE"


class PublicConformanceTests(unittest.TestCase):
    def test_manifest_shape_and_open_terms(self):
        self.assertTrue(MANIFEST.exists())
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(data["format"], "nova.public-conformance/0.1")
        self.assertEqual(data["version"], "0.1.0")
        self.assertTrue(data["scope"]["public"] is True)
        lic = data["license"]
        self.assertEqual(lic["spdx"], "MIT")
        self.assertEqual(lic["file"], "LICENSE")
        self.assertIn("MIT", lic["notice"])
        self.assertTrue((ROOT / lic["file"]).exists())
        lic_text = LICENSE.read_text(encoding="utf-8")
        self.assertIn("MIT License", lic_text)
        readme = README.read_text(encoding="utf-8")
        for needle in ["MIT", "manifest.json", "Open terms", "conformance/valid/", "conformance/invalid/"]:
            self.assertIn(needle, readme)

    def test_manifest_covers_actual_suite_files(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        suites = {s["name"]: s for s in data["suites"]}
        self.assertEqual(set(suites), {"valid", "invalid", "property", "compatibility-baseline"})

        valid = suites["valid"]["vectors"]
        expected_valid = []
        for nova in sorted(glob.glob(str(ROOT / "conformance/valid/*.nova"))):
            name = Path(nova).stem
            exp = str(Path(nova).with_suffix(".expected.json"))
            self.assertTrue(os.path.exists(exp), name)
            expected_valid.append({
                "id": name,
                "nova": f"conformance/valid/{name}.nova",
                "expected": f"conformance/valid/{name}.expected.json",
            })
        self.assertEqual(valid, expected_valid)

        invalid = suites["invalid"]["vectors"]
        expected_invalid = [
            {"id": Path(p).stem, "nova": f"conformance/invalid/{Path(p).name}"}
            for p in sorted(glob.glob(str(ROOT / "conformance/invalid/*.nova")))
        ]
        self.assertEqual(invalid, expected_invalid)

        prop = suites["property"]["vectors"]
        expected_prop = [
            {"id": Path(p).name, "path": f"conformance/property/{Path(p).name}"}
            for p in sorted(glob.glob(str(ROOT / "conformance/property/*")))
            if os.path.isfile(p)
        ]
        self.assertEqual(prop, expected_prop)

        compat = suites["compatibility-baseline"]["vectors"]
        expected_compat = [
            {"id": Path(p).name, "path": f"conformance/compatibility-baseline/{Path(p).name}"}
            for p in sorted(glob.glob(str(ROOT / "conformance/compatibility-baseline/*")))
            if os.path.isfile(p)
        ]
        self.assertEqual(compat, expected_compat)

        self.assertEqual(data["counts"], {k: len(v["vectors"]) for k, v in suites.items()})
        self.assertEqual(data["total_vectors"], sum(len(v["vectors"]) for v in suites.values()))

    def test_referenced_files_exist_and_are_stable(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        seen = set()
        for suite in data["suites"]:
            self.assertTrue((ROOT / suite["path"]).exists(), suite["name"])
            for vector in suite["vectors"]:
                for key in ("nova", "expected", "path"):
                    if key in vector:
                        rel = vector[key]
                        self.assertFalse(rel.startswith("/"))
                        self.assertNotIn("..", rel.replace("\\", "/").split("/"))
                        p = ROOT / rel
                        self.assertTrue(p.exists(), rel)
                        self.assertTrue(p.is_file(), rel)
                        seen.add(rel)
        self.assertEqual(
            len(seen),
            sum(1 for s in data["suites"] for v in s["vectors"] for k in ("nova", "expected", "path") if k in v),
        )

    def test_public_suite_is_runnable_through_existing_conformance_runner(self):
        # Smoke check: public manifest points at suites the existing runner accepts.
        from nova import conformance

        cases = conformance.load_cases(ROOT / "conformance")
        valid_cases = [c for c in cases if c.kind == "valid"]
        invalid_cases = [c for c in cases if c.kind == "invalid"]
        self.assertGreater(len(valid_cases), 0)
        self.assertGreater(len(invalid_cases), 0)
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        suites = {s["name"]: s for s in data["suites"]}
        self.assertEqual(len(valid_cases), len(suites["valid"]["vectors"]))
        self.assertEqual(len(invalid_cases), len(suites["invalid"]["vectors"]))


if __name__ == "__main__":
    unittest.main()
