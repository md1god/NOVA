import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

from nova.catalog import CATALOG_FORMAT, build_catalog, validate_experiment_proposal
from nova.errors import NovaError
from nova.experiment import canonical_digest, derive_finding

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


def sample_observations():
    # Deterministic raw observations. With seed=7, permutations=999, these
    # produce stable p-values via the real permutation test implementation.
    return {
        "c1": {"x": [1.0, 2.0, 3.0, 4.0, 5.0], "y": [10.0, 11.0, 12.0, 13.0, 14.0]},
        "c2": {"x": [1.0, 2.0, 3.0, 4.0, 5.0], "y": [1.1, 2.1, 2.9, 4.2, 5.1]},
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

    def test_validate_proposal_recomputes_p_values_from_observations(self):
        experiment = sample_experiment()
        observations = sample_observations()
        result = validate_experiment_proposal({"experiment": experiment, "observations": observations})
        self.assertTrue(result["accepted"])
        self.assertTrue(result["derived"])
        self.assertTrue(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "observations")
        recomputed = result["recomputedPValues"]
        self.assertEqual(set(recomputed), {"c1", "c2"})
        for p in recomputed.values():
            self.assertIsInstance(p, float)
            self.assertTrue(0.0 <= p <= 1.0)
        # Recomputed p-values must drive the derived finding.
        self.assertEqual(result["derivedFinding"], derive_finding(experiment, recomputed))
        # Deterministic: same inputs -> same result.
        result2 = validate_experiment_proposal({"experiment": experiment, "observations": observations})
        self.assertEqual(result2["recomputedPValues"], recomputed)
        self.assertEqual(result2["derivedFinding"], result["derivedFinding"])

    def test_validate_proposal_observations_match_or_reject_p_values_and_finding(self):
        experiment = sample_experiment()
        observations = sample_observations()
        base = validate_experiment_proposal({"experiment": experiment, "observations": observations})
        recomputed = base["recomputedPValues"]
        finding = base["derivedFinding"]

        # All consistent: accepted.
        ok = validate_experiment_proposal({
            "experiment": experiment,
            "observations": observations,
            "p_values": recomputed,
            "finding": finding,
        })
        self.assertTrue(ok["accepted"])
        self.assertTrue(ok["p_values_recomputed"])
        self.assertEqual(ok["p_values_source"], "observations")

        # Mismatched supplied p_values: rejected (even if finding would match p_values).
        bad_p = dict(recomputed)
        bad_p["c2"] = 0.5 if recomputed["c2"] != 0.5 else 0.4
        with self.assertRaises(NovaError) as ctx:
            validate_experiment_proposal({"experiment": experiment, "observations": observations, "p_values": bad_p})
        self.assertIn("does not match p-value recomputed from observations", str(ctx.exception))

        # Mismatched finding: rejected.
        bad_finding = json.loads(json.dumps(finding))
        bad_finding["status"] = "inconclusive" if finding["status"] != "inconclusive" else "supported"
        # keep evidence consistent with status to isolate the mismatch path? No: validate_finding
        # will reject inconsistent status/evidence. So make a structurally valid but wrong finding.
        bad_finding2 = derive_finding(experiment, {"c1": 0.5, "c2": 0.5})
        # ensure it's actually different
        if bad_finding2 == finding:
            bad_finding2 = derive_finding(experiment, {"c1": 0.001, "c2": 0.001})
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": observations, "finding": bad_finding2})

    def test_validate_proposal_observations_fail_closed_on_bad_shape(self):
        experiment = sample_experiment()
        # wrong comparison ids
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": {"c1": {"x": [1.0], "y": [2.0]}}})
        # unknown key inside observation
        bad = sample_observations()
        bad["c1"] = {"x": [1.0, 2.0], "y": [3.0, 4.0], "z": [5.0, 6.0]}
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": bad})
        # missing key
        bad2 = sample_observations()
        bad2["c1"] = {"x": [1.0, 2.0]}
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": bad2})
        # not an object
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": [1, 2]})
        # observation entry not an object
        bad3 = sample_observations()
        bad3["c1"] = [1, 2, 3]
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment, "observations": bad3})

    def test_validate_proposal_recomputes_contingency_test_from_observations(self):
        experiment = sample_experiment()
        experiment["family"]["comparisons"] = [{"id": "c1", "description": "only"}]
        experiment["preregistration"] = dict(experiment["preregistration"], test="core.stats.fisher_exact")
        observations = {"c1": {"a": 1, "b": 9, "c": 9, "d": 1}}
        result = validate_experiment_proposal({"experiment": experiment, "observations": observations})
        self.assertTrue(result["accepted"])
        self.assertTrue(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "observations")
        self.assertAlmostEqual(result["recomputedPValues"]["c1"], 0.001093333910671372, places=15)
        self.assertEqual(result["derivedFinding"]["status"], "supported")

        # chi_square too
        experiment2 = sample_experiment()
        experiment2["family"]["comparisons"] = [{"id": "c1", "description": "only"}]
        experiment2["preregistration"] = dict(experiment2["preregistration"], test="core.stats.chi_square")
        observations2 = {"c1": {"a": 10, "b": 10, "c": 10, "d": 10}}
        result2 = validate_experiment_proposal({"experiment": experiment2, "observations": observations2})
        self.assertTrue(result2["p_values_recomputed"])
        self.assertEqual(result2["recomputedPValues"]["c1"], 1.0)
        self.assertEqual(result2["derivedFinding"]["status"], "inconclusive")

        # bad contingency shape rejected
        with self.assertRaises(NovaError):
            validate_experiment_proposal({"experiment": experiment2, "observations": {"c1": {"x": [1.0], "y": [2.0]}}})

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

    def test_cli_validates_proposal_with_observations(self):
        proposal = {"experiment": sample_experiment(), "observations": sample_observations()}
        proposal_path = ROOT / "tmp-proposal-obs.json"
        try:
            proposal_path.write_text(json.dumps(proposal), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(TOOL), "--validate-proposal", str(proposal_path)],
                                  cwd=ROOT, capture_output=True, text=True, check=True)
        finally:
            if proposal_path.exists():
                proposal_path.unlink()
        result = json.loads(proc.stdout)
        self.assertTrue(result["accepted"])
        self.assertTrue(result["derived"])
        self.assertTrue(result["p_values_recomputed"])
        self.assertEqual(result["p_values_source"], "observations")
        self.assertIn("recomputedPValues", result)


if __name__ == "__main__":
    unittest.main()
