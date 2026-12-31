import json
import unittest
from pathlib import Path

from nova.numeric import (
    NUM_OPS,
    POLICY_FORMAT,
    TIE_RTOL,
    determinism_policy,
    operation_policy,
)


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "determinism-policy.md"


class DeterminismPolicyTests(unittest.TestCase):
    def test_policy_covers_all_numeric_ops(self):
        policy = determinism_policy()
        self.assertEqual(policy["format"], POLICY_FORMAT)
        self.assertEqual(set(policy["operations"].keys()), set(NUM_OPS.keys()))
        self.assertEqual(len(policy["operations"]), len(NUM_OPS))
        # JSON-serializable and deterministic
        self.assertEqual(json.dumps(policy, sort_keys=True), json.dumps(determinism_policy(), sort_keys=True))

    def test_operation_records_have_required_fields(self):
        policy = determinism_policy()
        required = {"op", "family", "determinism", "number_format", "rounding", "nan_inf", "tolerance", "notes"}
        for op in NUM_OPS:
            rec = policy["operations"][op]
            self.assertEqual(set(rec.keys()), required, op)
            self.assertEqual(rec["op"], op)
            self.assertEqual(rec["determinism"], "bit-identical")
            self.assertIsInstance(rec["family"], str)
            self.assertIsInstance(rec["notes"], str)
            self.assertIn("kind", rec["tolerance"])

    def test_representative_family_mapping(self):
        cases = {
            "core.i32.to_f64": ("cast", "exact-ulp"),
            "core.f64.add": ("f64_arith", "exact-ulp"),
            "core.f64.sqrt": ("f64_arith", "exact-ulp"),
            "core.f64.eq": ("f64_compare", "exact-ulp"),
            "core.f64a.get": ("array_structural", "exact"),
            "core.f64a.sum": ("sum_mean", "exact-fsum-or-rational-fallback"),
            "core.f64a.mean": ("sum_mean", "exact-fsum-or-rational-fallback"),
            "core.f64a.dot": ("dot", "exact-fsum-products"),
            "core.f64m.matmul": ("dot", "exact-fsum-products"),
            "core.f64a.var.sample": ("variance_std", "scaled-fallback-binary64"),
            "core.f64a.min": ("minmax", "exact"),
            "core.f64a.rank": ("rank", "exact-average-rank"),
            "core.f64a.corr.pearson": ("corr", "binary64-deterministic"),
            "core.stats.permutation_test.corr": ("permutation_test", "pvalue-add-one"),
            "core.stats.bootstrap_ci.mean": ("bootstrap_ci", "percentile-index-deterministic"),
            "core.stats.p_adjust.bh": ("p_adjust", "binary64-deterministic"),
            "core.stats.scan.corr.p": ("permutation_test", "pvalue-add-one"),
            "core.stats.scan.corr.r": ("scan", "inherits-corr-or-permutation"),
            "core.stats.fisher_exact": ("exact_count", "exact-integer-or-rational"),
            "core.stats.power.two_proportion": ("simulation", "seeded-simulation-deterministic"),
            "core.stats.split.discovery": ("split_confirm", "exact-or-inherits"),
            "core.stats.confirm.bh": ("split_confirm", "exact-or-inherits"),
            "core.bool.assert": ("assertion", "exact"),
        }
        for op, (family, tol_kind) in cases.items():
            rec = operation_policy(op)
            self.assertEqual(rec["family"], family, op)
            self.assertEqual(rec["tolerance"]["kind"], tol_kind, op)

    def test_prng_and_tie_policy(self):
        policy = determinism_policy()
        self.assertEqual(policy["prng"]["algorithm"], "SplitMix64")
        self.assertEqual(policy["prng"]["seed"], "i32 input reduced mod 2^64")
        self.assertIn("Fisher-Yates", policy["prng"]["sampling"])
        self.assertEqual(policy["resampling"]["p_value"], "add-one (1+count)/(B+1), two-sided")
        self.assertEqual(policy["resampling"]["tie_tolerance_rtol"], TIE_RTOL)
        perm = operation_policy("core.stats.permutation_test.mean_diff")
        self.assertEqual(perm["tolerance"]["tie_rtol"], TIE_RTOL)
        self.assertIn("conservative", perm["tolerance"]["tie_rule"])

    def test_unknown_op_fails_closed(self):
        with self.assertRaises(Exception) as ctx:
            operation_policy("core.nope")
        self.assertIn("Unknown numeric operation", str(ctx.exception))

    def test_doc_exists_and_mentions_key_policy(self):
        self.assertTrue(DOC.exists())
        text = DOC.read_text(encoding="utf-8")
        for needle in [
            "nova.determinism-policy/0.1",
            "IEEE-754 binary64",
            "NaN/Inf",
            "SplitMix64",
            "add-one `(1 + count) / (B + 1)`",
            "TIE_RTOL",
            "1e-12",
            "math.fsum",
            "core.f64.add",
            "core.stats.permutation_test.*",
            "core.stats.fisher_exact",
        ]:
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
