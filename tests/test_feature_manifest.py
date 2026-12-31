import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.catalog import build_catalog


def load_tool():
    path = ROOT / "tools" / "nova_feature_manifest.py"
    spec = importlib.util.spec_from_file_location("nova_feature_manifest", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class FeatureManifestTests(unittest.TestCase):
    def test_manifest_is_deterministic_and_grounded(self):
        tool = load_tool()
        m1 = tool.build_manifest(ROOT)
        m2 = tool.build_manifest(ROOT)
        self.assertEqual(m1, m2)
        self.assertEqual(m1["format"], tool.FORMAT)

        catalog = build_catalog()
        impl = m1["evidence"]["implementation"]
        self.assertEqual(impl["operation_count"], len(catalog["operations"]))
        self.assertEqual(impl["catalog_format"], catalog["format"])
        self.assertEqual(sum(impl["domains"].values()), len(catalog["operations"]))
        self.assertGreaterEqual(impl["experiment_operation_count"], 1)

        conf = m1["evidence"]["conformance"]
        valid = list((ROOT / "conformance" / "valid").rglob("*.nova"))
        invalid = list((ROOT / "conformance" / "invalid").rglob("*.nova"))
        self.assertEqual(conf["valid_cases"], len(valid))
        self.assertEqual(conf["invalid_cases"], len(invalid))
        self.assertEqual(conf["total_cases"], len(valid) + len(invalid))

        status = m1["status"]
        self.assertEqual(status["core_ops_registered"], len(catalog["operations"]))
        self.assertEqual(status["conformance_corpus_cases"], len(valid) + len(invalid))
        self.assertEqual(status["change_notes_complete"], len(m1["evidence"]["roadmap_notes"]["complete_notes"]))
        self.assertEqual(status["change_notes_partial"], len(m1["evidence"]["roadmap_notes"]["partial_notes"]))

    def test_cli_output_and_check(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "manifest.json"
            cmd = [sys.executable, str(ROOT / "tools" / "nova_feature_manifest.py"), "--output", str(out)]
            res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["format"], "nova.feature-status-manifest/0.1")

            check = subprocess.run(cmd + ["--check"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stderr + check.stdout)

            out.write_text("{}\n", encoding="utf-8")
            bad = subprocess.run(cmd + ["--check"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("out of date", bad.stderr)


if __name__ == "__main__":
    unittest.main()

