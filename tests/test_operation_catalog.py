import json
import subprocess
import sys
import unittest
from pathlib import Path

from nova.catalog import CATALOG_FORMAT, build_catalog, validate_experiment_proposal
from nova.errors import NovaError
from nova.experiment import canonical_digest, derive_finding

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "op_catalog.py"


def sample_experiment():
    return {
        "format": "nova.experiment/0.1",
        "experimentId": "exp-catalog-1",
        "hypothesis": "A differs from B",
        "nullModel": {"kind": "permutation", "description": "labels exchangeable"},
        "preregistration": {"alpha": 0.05, "test": "core.stats.permutation_test.mean_diff",
                            "permutations": 999, "seed": 7},
        "data": [{"id": "d1", "sha256": "0" * 64, "reference": "fixture://d1"}],
        "family": {
            "correction": "bonferroni",
            "comparisons": [
                {"id": "c1", "description": "primary"},
                {"id": "c2", "description": "secondary"},
            ],
        },
    }


class OperationCatalogTests(unittest.TestCase):
    def test_catalog_is_deterministic_and_covers_registered_ops(self):
        catalog = build_catalog()
        self.assertEqual(catalog["format"], CATALOG_FORMAT)
        self.assertEqual(catalog, build_catalog())
        names = [op["name"] for op in catalog["operations"]]
        self.assertEqual(names, sorted(names))
        self.assertIn("core.stats.permutation_test.mean_diff", names)
        self.assertIn("core.f64m.matmul", names)
        self.assertIn("core.bytes.eq", names)
        self.assertIn("core.str.normalize_arabic.arabic_1", names)
        # every cataloged op has the declared signature shape
        for op in catalog["operations"]:
            self.assertEqual(set(op).issuperset({"name", "domain", "inputs", "input_types", "output", "deterministic"}), True)
            self.assertIsInstance(op["inputs"], list)
            self.assertIsInstance(op["input_types"], list)
            self.assertEqual(len(op["inputs"]), len(op["input_types"]))
            self.assertIsInstance(op["output"], str)

    def test_catalog_experiment_section_declares_supported_operations(self):
        catalog = build_catalog()
        exp = catalog["experiment"]
        self.assertEqual(exp["experiment_format"], "nova.experiment/0.1")
        self.assertEqual(exp["finding_format"], "nova.finding/0.1")
        self.assertEqual(exp["corrections"], ["benjamini-hochberg", "bonferroni"])
        self.assertIn("core.stats.permutation_test.mean_diff", exp["operations"])
        self.assertIn("core.stats.chi_square", exp["operations"])
        self.assertNotIn("core.i32.add.checked", exp["operations"])

    def test_validate_proposal_accepts_p_values_and_replays_finding(self):
        experiment = sample_experiment()
        p_values = {"c1": 0.01, "c2": 0.5}
        result = validate_experiment_proposal({"experiment": experiment, "p_values": p_values})
        self.assertTrue(result["accepted"])
        self.assertTrue(result["derived"])
        self.assertFalse(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "proposal")
        self.assertEqual(result["experimentDigest"], canonical_digest(experiment))
        self.assertEqual(result["derivedFinding"]["status"], "supported")
        # supplying the derived finding must also be accepted
        finding = derive_finding(experiment, p_values)
        result2 = validate_experiment_proposal({"experiment": experiment, "finding": finding, "p_values": p_values})
        self.assertTrue(result2["accepted"])
        self.assertTrue(result2["derived"])
        self.assertFalse(result2["p_values_recomputed"])
        self.assertEqual(result2["derivedFinding"], finding)

    def test_validate_proposal_accepts_finding_only_by_replaying_p_values(self):
        experiment = sample_experiment()
        finding = derive_finding(experiment, {"c1": 0.2, "c2": 0.4})
        result = validate_experiment_proposal({"experiment": experiment, "finding": finding})
        self.assertTrue(result["accepted"])
        self.assertTrue(result["derived"])
        self.assertFalse(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "finding")
        self.assertEqual(result["status"], "inconclusive")

    def test_validate_proposal_rejects_mismatched_or_unknown(self):
        experiment = sample_experiment()
        bad = derive_finding(experiment, {"c1": 0.01, "c2": 0.5})
        bad["status"] = "inconclusive"
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "finding": bad})
        unknown = dict(sample_experiment())
        unknown["preregistration"] = dict(unknown["preregistration"], test="core.stats.not_real")
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": unknown, "p_values": {"c1": 0.1, "c2": 0.2}})
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"p_values": {"c1": 0.1}})
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment})

    def test_validate_proposal_rejects_non_hypothesis_test_ops(self):
        # Only real hypothesis-test operations may be declared as preregistration.test.
        # Adjustment/split/power/MDE operations are not hypothesis tests.
        for op in [
            "core.stats.p_adjust.bonferroni",
            "core.stats.p_adjust.bh",
            "core.stats.confirm.bh",
            "core.stats.split.discovery",
            "core.stats.split.holdout",
            "core.stats.power.two_proportion",
            "core.stats.mde.two_proportion",
            "core.stats.scan.corr.r",
            "core.stats.cohens_d",
        ]:
            experiment = sample_experiment()
            experiment["preregistration"] = dict(experiment["preregistration"], test=op)
            with self.assertRaises(NovaError, msg=op):
                validate_experiment_proposal({"experiment": experiment, "p_values": {"c1": 0.1, "c2": 0.2}})

    def test_validate_proposal_reports_derivation_not_data_replay(self):
        experiment = sample_experiment()
        p_values = {"c1": 0.01, "c2": 0.5}
        result = validate_experiment_proposal({"experiment": experiment, "p_values": p_values})
        self.assertTrue(result["accepted"])
        # P-values come from the proposer; NOVA only replays the deterministic derivation.
        self.assertNotIn("replayed", result)
        self.assertTrue(result["derived"])
        self.assertFalse(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "proposal")

    def test_cli_rejects_duplicate_json_keys_in_proposal(self):
        proposal = '{"experiment": {"format":"nova.experiment/0.1"}, "experiment": {}, "p_values": {"c1":0.1}}'
        proposal_path = ROOT / "tmp-proposal-dup.json"
        try:
            proposal_path.write_text(proposal, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(TOOL), "--validate-proposal", str(proposal_path)],
                                  cwd=ROOT, capture_output=True, text=True)
        finally:
            if proposal_path.exists():
                proposal_path.unlink()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Duplicate JSON key", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_cli_missing_proposal_file_exits_cleanly(self):
        proc = subprocess.run([sys.executable, str(TOOL), "--validate-proposal", "no-such-file.json"],
                              cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertTrue(proc.stderr.strip())

    def test_cli_prints_catalog_and_validates_proposal(self):
        proc = subprocess.run([sys.executable, str(TOOL)], cwd=ROOT, capture_output=True, text=True, check=True)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["format"], CATALOG_FORMAT)
        self.assertIn("operations", payload)

        proposal = {"experiment": sample_experiment(), "p_values": {"c1": 0.01, "c2": 0.2}}
        proposal_path = ROOT / "tmp-proposal.json"
        try:
            proposal_path.write_text(json.dumps(proposal), encoding="utf-8")
            proc2 = subprocess.run([sys.executable, str(TOOL), "--validate-proposal", str(proposal_path)],
                                  cwd=ROOT, capture_output=True, text=True, check=True)
        finally:
            if proposal_path.exists():
                proposal_path.unlink()
        result = json.loads(proc2.stdout)
        self.assertTrue(result["accepted"])
        self.assertTrue(result["derived"])
        self.assertFalse(result["p_values_recomputed"])


if __name__ == "__main__":
    unittest.main()