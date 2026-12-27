import copy
import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from nova.errors import NovaError
from nova.experiment import (
    EXPERIMENT_FORMAT,
    FINDING_FORMAT,
    MAX_BYTES,
    canonical_digest,
    main,
    read_experiment,
    read_finding,
    validate_experiment,
    validate_finding,
)


def experiment_doc():
    return {
        "format": EXPERIMENT_FORMAT,
        "experimentId": "exp-iris-001",
        "hypothesis": "Setosa petal length mean differs from versicolor at the preregistered level.",
        "nullModel": {"kind": "exchangeability", "description": "Group labels are exchangeable."},
        "preregistration": {
            "alpha": 0.05,
            "test": "two-sided permutation mean difference",
            "permutations": 10000,
            "seed": 12345,
        },
        "data": [{
            "id": "iris",
            "sha256": "a" * 64,
            "reference": "https://example.invalid/iris.csv",
        }],
        "family": {
            "comparisons": [
                {"id": "petal-length", "description": "setosa vs versicolor petal length"},
                {"id": "petal-width", "description": "setosa vs versicolor petal width"},
            ],
            "correction": "bonferroni",
        },
    }


def finding_doc(experiment, status="supported", raw=(0.01, 0.20), corrected=None):
    if corrected is None:
        if experiment["family"]["correction"] == "bonferroni":
            n = len(experiment["family"]["comparisons"])
            corrected = tuple(min(1.0, p * n) for p in raw)
        else:
            corrected = raw
    ids = [c["id"] for c in experiment["family"]["comparisons"]]
    return {
        "format": FINDING_FORMAT,
        "experimentId": experiment["experimentId"],
        "experimentDigest": canonical_digest(experiment),
        "status": status,
        "evidence": {
            "testCount": len(ids),
            "tests": [
                {"comparison": ident, "pValue": p, "correctedPValue": q}
                for ident, p, q in zip(ids, raw, corrected)
            ],
        },
    }


class ExperimentSchemaTests(unittest.TestCase):
    def test_valid_experiment_and_canonical_digest(self):
        exp = experiment_doc()
        self.assertIs(validate_experiment(exp), exp)
        self.assertEqual(read_experiment(json.dumps(exp).encode()), exp)
        self.assertEqual(canonical_digest(exp), canonical_digest(copy.deepcopy(exp)))
        self.assertEqual(len(canonical_digest(exp)), 64)

    def test_experiment_rejects_missing_required_fields(self):
        for key in ("format", "experimentId", "hypothesis", "nullModel",
                    "preregistration", "data", "family"):
            with self.subTest(key=key):
                exp = experiment_doc()
                del exp[key]
                with self.assertRaises(NovaError):
                    validate_experiment(exp)

    def test_experiment_rejects_unknown_fields_and_wrong_types(self):
        cases = [
            ("extra", lambda e: e.__setitem__("extra", 1)),
            ("format", lambda e: e.__setitem__("format", "nova.experiment/9")),
            ("empty-id", lambda e: e.__setitem__("experimentId", " ")),
            ("empty-hypothesis", lambda e: e.__setitem__("hypothesis", "")),
            ("null-model-kind", lambda e: e["nullModel"].__setitem__("kind", "")),
            ("null-model-extra", lambda e: e["nullModel"].__setitem__("extra", True)),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                exp = experiment_doc()
                mutate(exp)
                with self.assertRaises(NovaError):
                    validate_experiment(exp)

    def test_preregistration_validation(self):
        cases = [
            ("alpha-zero", "alpha", 0),
            ("alpha-one", "alpha", 1),
            ("alpha-bool", "alpha", True),
            ("alpha-nan", "alpha", math.nan),
            ("test", "test", ""),
            ("permutations-zero", "permutations", 0),
            ("permutations-bool", "permutations", True),
            ("permutations-huge", "permutations", 10_000_001),
            ("seed-negative", "seed", -1),
            ("seed-huge", "seed", 2**64),
            ("seed-bool", "seed", False),
        ]
        for name, key, value in cases:
            with self.subTest(name=name):
                exp = experiment_doc()
                exp["preregistration"][key] = value
                with self.assertRaises(NovaError):
                    validate_experiment(exp)

    def test_oversized_in_memory_numeric_fields_raise_nova_error(self):
        huge = 10 ** 400

        exp = experiment_doc()
        exp["preregistration"]["alpha"] = huge
        with self.assertRaisesRegex(NovaError, "finite number"):
            validate_experiment(exp)

        exp = experiment_doc()
        finding = finding_doc(exp)
        finding["evidence"]["tests"][0]["pValue"] = huge
        with self.assertRaisesRegex(NovaError, "finite number"):
            validate_finding(finding, exp)

    def test_data_references_validation(self):
        cases = [
            ("empty", lambda e: e.__setitem__("data", [])),
            ("unknown", lambda e: e["data"][0].__setitem__("extra", 1)),
            ("bad-sha", lambda e: e["data"][0].__setitem__("sha256", "A" * 64)),
            ("short-sha", lambda e: e["data"][0].__setitem__("sha256", "a" * 63)),
            ("empty-ref", lambda e: e["data"][0].__setitem__("reference", "")),
            ("duplicate-id", lambda e: e["data"].append(copy.deepcopy(e["data"][0]))),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                exp = experiment_doc()
                mutate(exp)
                with self.assertRaises(NovaError):
                    validate_experiment(exp)

    def test_family_validation(self):
        cases = [
            ("empty", lambda e: e["family"].__setitem__("comparisons", [])),
            ("bad-correction", lambda e: e["family"].__setitem__("correction", "none")),
            ("duplicate", lambda e: e["family"]["comparisons"].append(
                copy.deepcopy(e["family"]["comparisons"][0]))),
            ("missing-description", lambda e: e["family"]["comparisons"][0].pop("description")),
            ("empty-id", lambda e: e["family"]["comparisons"][0].__setitem__("id", "")),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                exp = experiment_doc()
                mutate(exp)
                with self.assertRaises(NovaError):
                    validate_experiment(exp)

    def test_supersedes_requires_reason_and_different_id(self):
        exp = experiment_doc()
        exp["supersedes"] = {"experimentId": "exp-iris-000", "reason": "Corrected data hash after audit."}
        validate_experiment(exp)
        for sup in (
            {"experimentId": "exp-iris-000"},
            {"experimentId": "exp-iris-000", "reason": ""},
            {"experimentId": "exp-iris-001", "reason": "same id"},
            {"experimentId": "exp-iris-000", "reason": "x", "extra": 1},
        ):
            with self.subTest(sup=sup):
                bad = experiment_doc()
                bad["supersedes"] = sup
                with self.assertRaises(NovaError):
                    validate_experiment(bad)


class FindingSchemaTests(unittest.TestCase):
    def test_valid_supported_and_refuted_findings(self):
        exp = experiment_doc()
        good = finding_doc(exp, status="supported", raw=(0.01, 0.20))
        self.assertIs(validate_finding(good, exp), good)
        self.assertEqual(read_finding(json.dumps(good).encode(), exp), good)
        refuted = finding_doc(exp, status="refuted", raw=(0.30, 0.80), corrected=(0.60, 1.0))
        validate_finding(refuted, exp)

    def test_unreviewed_allows_null_evidence(self):
        exp = experiment_doc()
        doc = finding_doc(exp)
        doc["status"] = "unreviewed"
        doc["evidence"] = None
        validate_finding(doc, exp)

    def test_reviewed_status_requires_evidence(self):
        exp = experiment_doc()
        for status in ("supported", "refuted", "inconclusive"):
            with self.subTest(status=status):
                doc = finding_doc(exp, status=status)
                doc["evidence"] = None
                with self.assertRaises(NovaError):
                    validate_finding(doc, exp)

    def test_supported_requires_corrected_pvalue_at_or_below_alpha(self):
        exp = experiment_doc()
        doc = finding_doc(exp, status="supported", raw=(0.10, 0.20), corrected=(0.20, 0.40))
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)

    def test_inconclusive_with_no_significant_corrected_pvalue_is_valid(self):
        exp = experiment_doc()
        doc = finding_doc(
            exp, status="inconclusive", raw=(0.30, 0.40), corrected=(0.60, 0.80)
        )
        self.assertIs(validate_finding(doc, exp), doc)

    def test_inconclusive_must_not_have_significant_corrected_pvalue(self):
        exp = experiment_doc()
        doc = finding_doc(
            exp, status="inconclusive", raw=(0.01, 0.20), corrected=(0.02, 0.40)
        )
        with self.assertRaisesRegex(NovaError, "inconclusive finding must not contain"):
            validate_finding(doc, exp)

    def test_refuted_must_not_have_significant_corrected_pvalue(self):
        exp = experiment_doc()
        doc = finding_doc(exp, status="refuted", raw=(0.01, 0.20))
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)

    def test_finding_binds_exact_preregistered_experiment(self):
        exp = experiment_doc()
        doc = finding_doc(exp)
        changed = copy.deepcopy(exp)
        changed["preregistration"]["alpha"] = 0.10
        with self.assertRaises(NovaError):
            validate_finding(doc, changed)
        wrong_id = copy.deepcopy(doc)
        wrong_id["experimentId"] = "other"
        with self.assertRaises(NovaError):
            validate_finding(wrong_id, exp)
        wrong_digest = copy.deepcopy(doc)
        wrong_digest["experimentDigest"] = "b" * 64
        with self.assertRaises(NovaError):
            validate_finding(wrong_digest, exp)

    def test_reviewed_finding_requires_experiment_context(self):
        exp = experiment_doc()
        doc = finding_doc(exp, status="supported")
        with self.assertRaises(NovaError):
            validate_finding(doc)

    def test_evidence_validation(self):
        exp = experiment_doc()
        base = finding_doc(exp)
        cases = [
            ("missing-testcount", lambda d: d["evidence"].pop("testCount")),
            ("testcount-mismatch", lambda d: d["evidence"].__setitem__("testCount", 3)),
            ("testcount-zero", lambda d: d["evidence"].__setitem__("testCount", 0)),
            ("testcount-bool", lambda d: d["evidence"].__setitem__("testCount", True)),
            ("tests-not-list", lambda d: d["evidence"].__setitem__("tests", {})),
            ("p-too-high", lambda d: d["evidence"]["tests"][0].__setitem__("pValue", 1.1)),
            ("p-negative", lambda d: d["evidence"]["tests"][0].__setitem__("pValue", -0.1)),
            ("p-nan", lambda d: d["evidence"]["tests"][0].__setitem__("pValue", math.nan)),
            ("corrected-too-small", lambda d: d["evidence"]["tests"][0].__setitem__("correctedPValue", 0.001)),
            ("missing-corrected", lambda d: d["evidence"]["tests"][0].pop("correctedPValue")),
            ("duplicate-comparison", lambda d: d["evidence"]["tests"][1].__setitem__(
                "comparison", d["evidence"]["tests"][0]["comparison"])),
            ("unknown-test-field", lambda d: d["evidence"]["tests"][0].__setitem__("extra", 1)),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(NovaError):
                    validate_finding(doc, exp)

    def test_correction_is_recomputed_and_not_just_trusted(self):
        exp = experiment_doc()
        doc = finding_doc(exp, raw=(0.01, 0.20), corrected=(0.03, 0.40))
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)

        bh = experiment_doc()
        bh["family"]["correction"] = "benjamini-hochberg"
        # raw sorted: 0.01 (rank 1), 0.20 (rank 2); adjusted = min(1, 0.01*2/1)=0.02, 0.20
        doc_bh = finding_doc(bh, raw=(0.01, 0.20), corrected=(0.02, 0.20))
        validate_finding(doc_bh, bh)
        wrong_bh = finding_doc(bh, raw=(0.01, 0.20), corrected=(0.01, 0.20))
        with self.assertRaises(NovaError):
            validate_finding(wrong_bh, bh)

    def test_corrected_pvalue_tolerance_cannot_flip_alpha_classification(self):
        cases = (
            ("bonferroni", (0.05, 0.40), (0.05, 0.40)),
            ("benjamini-hochberg", (0.05, 0.20), (0.05, 0.20)),
        )
        for correction, supplied, exact_boundary in cases:
            with self.subTest(correction=correction):
                exp = experiment_doc()
                exp["family"]["correction"] = correction
                # The exact first correction is 0.0500000000005 (> alpha), but
                # the former 1e-12 absolute tolerance accepted 0.05 as significant.
                doc = finding_doc(
                    exp,
                    status="supported",
                    raw=(0.02500000000025, 0.20),
                    corrected=supplied,
                )
                with self.assertRaisesRegex(
                    NovaError, f"does not match the declared {correction} correction"
                ):
                    validate_finding(doc, exp)

                # An exact boundary value remains valid and significant.
                exact = finding_doc(
                    exp,
                    status="supported",
                    raw=(0.025, 0.20),
                    corrected=exact_boundary,
                )
                validate_finding(exact, exp)

    def test_comparison_set_must_match_family(self):
        exp = experiment_doc()
        doc = finding_doc(exp)
        doc["evidence"]["tests"][0]["comparison"] = "other"
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)

    def test_unhashable_enum_values_are_rejected_as_nova_errors(self):
        exp = experiment_doc()
        exp["family"]["correction"] = []
        with self.assertRaises(NovaError):
            validate_experiment(exp)

        exp = experiment_doc()
        doc = finding_doc(exp)
        doc["status"] = []
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)

    def test_finding_rejects_unknown_fields_and_bad_status(self):
        exp = experiment_doc()
        doc = finding_doc(exp)
        doc["extra"] = 1
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)
        doc = finding_doc(exp)
        doc["status"] = "proven"
        with self.assertRaises(NovaError):
            validate_finding(doc, exp)


class ExperimentJsonHardeningTests(unittest.TestCase):
    def test_duplicate_forbidden_nonfinite_and_oversized_json(self):
        exp = experiment_doc()
        text = json.dumps(exp)
        dup = text[:-1] + ', "format": "nova.experiment/0.1"}'
        with self.assertRaises(NovaError):
            read_experiment(dup.encode())
        proto = b'{"__proto__": 1}'
        with self.assertRaises(NovaError):
            read_experiment(proto)
        nan = text.replace("0.05", "NaN")
        with self.assertRaises(NovaError):
            read_experiment(nan.encode())
        with self.assertRaises(NovaError):
            read_experiment(b" " * (MAX_BYTES + 1))
        deep = b"[" * 100 + b"]" * 100
        with self.assertRaises(NovaError):
            read_experiment(deep)

    def test_cli_validates_experiment_and_finding(self):
        exp = experiment_doc()
        finding = finding_doc(exp)
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "experiment.json"
            fp = Path(tmp) / "finding.json"
            ep.write_text(json.dumps(exp), encoding="utf-8")
            fp.write_text(json.dumps(finding), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = main([str(ep)])
            self.assertEqual(rc, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["format"], EXPERIMENT_FORMAT)
            self.assertEqual(payload["digest"], canonical_digest(exp))
            self.assertEqual(err.getvalue(), "")

            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = main([str(fp), "--experiment", str(ep)])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out.getvalue())["format"], FINDING_FORMAT)

            finding["experimentDigest"] = "0" * 64
            fp.write_text(json.dumps(finding), encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                rc = main([str(fp), "--experiment", str(ep)])
            self.assertEqual(rc, 1)
            self.assertIn("does not match", err.getvalue())


if __name__ == "__main__":
    unittest.main()
