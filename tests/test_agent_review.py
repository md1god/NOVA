import copy
import hashlib
import json
import unittest

from nova.agent_protocol import canonical_json_bytes
from nova.agent_review import (
    FINDING_SEVERITIES,
    REPORT_FORMAT,
    REVIEW_FORMAT,
    VERDICTS,
    build_review_report,
    make_review,
    review_summary,
    validate_review,
)
from nova.errors import ErrorCategory, ErrorCode, NovaError

TARGET = "a" * 64
OTHER_TARGET = "b" * 64
AUTHOR = {"agent": "author-1", "model": "vendor/author-model"}
REVIEWER_A = {"agent": "reviewer-a", "model": "vendor/model-a"}
REVIEWER_B = {"agent": "reviewer-b", "model": "vendor/model-b"}
REVIEWER_C = {"agent": "reviewer-c", "model": "vendor/model-c"}


def finding(fid, severity="minor", category="correctness", message="message"):
    return {"id": fid, "severity": severity, "category": category, "message": message}


def review(review_id="r-1", reviewer=REVIEWER_A, verdict="approve", findings=(), **kwargs):
    return make_review(
        review_id,
        target_digest=kwargs.pop("target_digest", TARGET),
        author=kwargs.pop("author", AUTHOR),
        reviewer=reviewer,
        verdict=verdict,
        findings=list(findings),
        rationale=kwargs.pop("rationale", "checked the change"),
    )


class ReviewRecordTests(unittest.TestCase):
    def test_round_trip_digest_and_defensive_copy(self):
        r = review(
            findings=[
                finding("f-2", "info", "style", "naming"), 
                finding("f-1", "minor", "correctness", "missing edge case"),
            ]
        )
        self.assertEqual(r["format"], REVIEW_FORMAT)
        self.assertEqual(r["author"], AUTHOR)
        self.assertEqual(r["reviewer"], REVIEWER_A)
        self.assertEqual(r["verdict"], "approve")
        self.assertEqual([item["id"] for item in r["findings"]], ["f-1", "f-2"])
        body = {key: value for key, value in r.items() if key != "digest"}
        self.assertEqual(r["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        self.assertEqual(validate_review(r), r)
        copy_of = validate_review(r)
        copy_of["findings"].append({"id": "f-3"})
        self.assertEqual(len(r["findings"]), 2)
        with self.assertRaises(NovaError):
            validate_review([])
        with self.assertRaises(NovaError):
            validate_review("review")

    def test_independence_requires_different_agent_and_model(self):
        with self.assertRaises(NovaError) as ctx:
            review(reviewer={"agent": AUTHOR["agent"], "model": "vendor/other"})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        self.assertEqual(ctx.exception.category, ErrorCategory.CAPABILITY)
        with self.assertRaises(NovaError) as ctx:
            review(reviewer={"agent": "reviewer-z", "model": AUTHOR["model"]})
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        ok = review(reviewer={"agent": "reviewer-z", "model": "vendor/third-model"})
        self.assertEqual(ok["reviewer"]["agent"], "reviewer-z")
        for bad in (
            {"agent": "reviewer-a"},
            {"agent": "reviewer-a", "model": "vendor/m", "extra": "x"},
            {"agent": "", "model": "vendor/m"},
            {"agent": "bad agent", "model": "vendor/m"},
            {"agent": "reviewer-a", "model": "bad model name"},
            {"agent": "reviewer-a", "model": "vendor/" + "m" * 200},
            [],
        ):
            with self.assertRaises(NovaError):
                review(reviewer=bad)

    def test_verdict_finding_rules(self):
        reject = review(
            verdict="reject",
            findings=[finding("f-1", "blocker", "security", "untrusted path")],
        )
        self.assertEqual(reject["verdict"], "reject")
        reject_major = review("r-2", verdict="reject", findings=[finding("f-1", "major")])
        self.assertEqual(reject_major["verdict"], "reject")
        abstain = review("r-3", reviewer=REVIEWER_B, verdict="abstain", findings=[finding("f-1", "minor")])
        self.assertEqual(abstain["verdict"], "abstain")
        for kwargs in (
            {"verdict": "approve", "findings": [finding("f-1", "blocker")]},
            {"verdict": "approve", "findings": [finding("f-1", "major")]},
            {"verdict": "reject", "findings": []},
            {"verdict": "reject", "findings": [finding("f-1", "minor")]},
            {"verdict": "abstain", "findings": [finding("f-1", "major")]},
            {"verdict": "abstain", "findings": [finding("f-1", "blocker")]},
            {"verdict": "maybe", "findings": []},
            {"verdict": None, "findings": []},
        ):
            base = {"verdict": kwargs["verdict"], "findings": kwargs["findings"]}
            with self.assertRaises(NovaError, msg=str(base)):
                review(findings=base["findings"], verdict=base["verdict"])

    def test_findings_validation(self):
        valid = finding("f-1")
        for bad_finding in (
            {"id": "f-1", "severity": "minor", "category": "correctness"},
            {"id": "f-1", "severity": "minor", "category": "correctness", "message": "m", "extra": 1},
            {"id": "f-1", "severity": "fatal", "category": "correctness", "message": "m"},
            {"id": "f-1", "severity": "minor", "category": "Correctness", "message": "m"},
            {"id": "f-1", "severity": "minor", "category": "bad category", "message": "m"},
            {"id": "..", "severity": "minor", "category": "correctness", "message": "m"},
            {"id": "f-1", "severity": "minor", "category": "correctness", "message": ""},
            {"id": "f-1", "severity": "minor", "category": "correctness", "message": "x" * 2049},
            {"id": "f-1", "severity": "minor", "category": "correctness", "message": 3},
        ):
            with self.assertRaises(NovaError, msg=str(bad_finding)):
                review(findings=[bad_finding])
        with self.assertRaises(NovaError):
            review(findings=[valid, valid])
        with self.assertRaises(NovaError):
            review(findings="not a list")
        unsorted = review(findings=[finding("f-2"), finding("f-1")])
        tampered = copy.deepcopy(unsorted)
        tampered["findings"] = [unsorted["findings"][1], unsorted["findings"][0]]
        with self.assertRaises(NovaError):
            validate_review(tampered)

    def test_field_and_digest_tamper_rejection(self):
        r = review()
        tampered = copy.deepcopy(r)
        tampered["rationale"] = "rewritten"
        with self.assertRaises(NovaError) as ctx:
            validate_review(tampered)
        self.assertIn("digest", str(ctx.exception))
        for mutate in (
            lambda v: v.update(extra=1),
            lambda v: v.pop("rationale"),
            lambda v: v.update(format="nova.agent-review/9.9"),
            lambda v: v.update(review_id="../bad"),
            lambda v: v.update(review_id=3),
            lambda v: v.update(target_digest="A" * 64),
            lambda v: v.update(rationale=""),
            lambda v: v.update(rationale="x" * 4097),
            lambda v: v.update(rationale=3),
            lambda v: v.update(verdict="approve", findings=[finding("f-1", "blocker")]),
            lambda v: v.update(reviewer={"agent": AUTHOR["agent"], "model": "vendor/other"}),
            lambda v: v.update(reviewer={"agent": "reviewer-z", "model": AUTHOR["model"]}),
            lambda v: v.update(digest="0" * 64),
            lambda v: v.update(digest="nothex"),
        ):
            candidate = copy.deepcopy(r)
            mutate(candidate)
            with self.assertRaises(NovaError):
                validate_review(candidate)
        self.assertEqual(validate_review(r), r)
        with self.assertRaises(NovaError):
            review(rationale="")
        with self.assertRaises(NovaError):
            review(review_id="bad id!")


class ReportTests(unittest.TestCase):
    def test_unanimous_approval_and_deterministic_report(self):
        r1 = review("r-a", REVIEWER_A, "approve", [finding("f-1", "minor")])
        r2 = review("r-b", REVIEWER_B, "approve", [finding("f-2", "info", "style", "note")])
        report = build_review_report([r1, r2], target_digest=TARGET)
        self.assertEqual(report["format"], REPORT_FORMAT)
        self.assertEqual(report["review_count"], 2)
        self.assertTrue(report["quorum_met"])
        self.assertEqual(report["decision"], "approved")
        self.assertTrue(report["unanimous"])
        self.assertFalse(report["disagreement"])
        self.assertEqual(report["verdict_counts"], {"approve": 2, "reject": 0, "abstain": 0})
        self.assertEqual(report["severity_counts"], {"blocker": 0, "major": 0, "minor": 1, "info": 1})
        self.assertEqual(report["models"], ["vendor/model-a", "vendor/model-b"])
        self.assertEqual(report["model_count"], 2)
        self.assertTrue(report["cross_model"])
        self.assertEqual(
            report["pairs"],
            [{"left": "reviewer-a", "right": "reviewer-b", "agree": True}],
        )
        self.assertEqual(report["agreeing_pairs"], 1)
        self.assertEqual(report["disagreeing_pairs"], 0)
        self.assertEqual([item["review_id"] for item in report["reviews"]], ["r-a", "r-b"])
        self.assertEqual([item["digest"] for item in report["reviews"]], [r1["digest"], r2["digest"]])
        self.assertFalse(report["authenticated"])
        self.assertFalse(report["formal_proof"])
        body = {key: value for key, value in report.items() if key != "digest"}
        self.assertEqual(report["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        reversed_report = build_review_report([r2, r1], target_digest=TARGET)
        self.assertEqual(reversed_report, report)
        self.assertEqual(json.loads(json.dumps(report)), report)

    def test_mixed_verdicts_report_disagreement_and_fail_closed_decision(self):
        approve = review("r-a", REVIEWER_A, "approve")
        reject = review(
            "r-b", REVIEWER_B, "reject",
            [finding("f-1", "blocker", "security", "path traversal"), finding("f-2", "major", "correctness", "x")],
        )
        report = build_review_report([approve, reject], target_digest=TARGET)
        self.assertEqual(report["decision"], "rejected")
        self.assertFalse(report["unanimous"])
        self.assertTrue(report["disagreement"])
        self.assertEqual(report["verdict_counts"], {"approve": 1, "reject": 1, "abstain": 0})
        self.assertEqual(report["severity_counts"], {"blocker": 1, "major": 1, "minor": 0, "info": 0})
        self.assertEqual(
            report["pairs"],
            [{"left": "reviewer-a", "right": "reviewer-b", "agree": False}],
        )
        self.assertEqual(report["disagreeing_pairs"], 1)
        self.assertEqual(report["agreeing_pairs"], 0)

    def test_abstentions_need_resolution(self):
        approve = review("r-a", REVIEWER_A, "approve")
        abstain_a = review("r-b", REVIEWER_B, "abstain")
        report = build_review_report([approve, abstain_a], target_digest=TARGET)
        self.assertEqual(report["decision"], "needs_resolution")
        self.assertFalse(report["unanimous"])
        self.assertTrue(report["disagreement"])
        abstain_b = review("r-c", REVIEWER_C, "abstain")
        all_abstain = build_review_report([abstain_a, abstain_b], target_digest=TARGET)
        self.assertEqual(all_abstain["decision"], "needs_resolution")
        self.assertTrue(all_abstain["unanimous"])
        self.assertFalse(all_abstain["disagreement"])
        self.assertEqual(all_abstain["verdict_counts"], {"approve": 0, "reject": 0, "abstain": 2})

    def test_quorum_and_insufficient_reviews(self):
        approve = review("r-a", REVIEWER_A, "approve")
        single = build_review_report([approve], target_digest=TARGET)
        self.assertEqual(single["decision"], "insufficient_reviews")
        self.assertFalse(single["quorum_met"])
        self.assertEqual(single["min_reviewers"], 2)
        self.assertFalse(single["cross_model"])
        self.assertEqual(build_review_report([approve], target_digest=TARGET, min_reviewers=1)["decision"], "approved")
        empty = build_review_report([], target_digest=TARGET)
        self.assertEqual(empty["review_count"], 0)
        self.assertEqual(empty["decision"], "insufficient_reviews")
        self.assertEqual(empty["models"], [])
        self.assertEqual(empty["pairs"], [])
        self.assertFalse(empty["quorum_met"])
        self.assertFalse(empty["unanimous"])
        reject = review("r-b", REVIEWER_B, "reject", [finding("f-1", "blocker")])
        rejected_low_quorum = build_review_report([reject], target_digest=TARGET)
        self.assertEqual(rejected_low_quorum["decision"], "insufficient_reviews")
        for bad in (0, 33, True, "2", None, 1.5):
            with self.assertRaises(NovaError, msg=str(bad)):
                build_review_report([approve], target_digest=TARGET, min_reviewers=bad)
        with self.assertRaises(NovaError):
            build_review_report("not a list", target_digest=TARGET)
        with self.assertRaises(NovaError):
            build_review_report([approve], target_digest="not-a-digest")

    def test_panel_independence_and_digest_rules(self):
        r_a = review("r-a", REVIEWER_A, "approve")
        r_b = review("r-b", REVIEWER_B, "approve")
        dup_agent = review("r-dup-agent", {"agent": "reviewer-a", "model": "vendor/model-z"}, "approve")
        with self.assertRaises(NovaError) as ctx:
            build_review_report([r_a, dup_agent], target_digest=TARGET)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        dup_model = review("r-dup-model", {"agent": "reviewer-z", "model": REVIEWER_A["model"]}, "approve")
        with self.assertRaises(NovaError) as ctx:
            build_review_report([r_a, dup_model], target_digest=TARGET)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        dup_id = review("r-a", REVIEWER_C, "approve")
        with self.assertRaises(NovaError) as ctx:
            build_review_report([r_a, dup_id], target_digest=TARGET)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        wrong_target = review("r-wrong", REVIEWER_B, "approve", target_digest=OTHER_TARGET)
        with self.assertRaises(NovaError) as ctx:
            build_review_report([r_a, wrong_target], target_digest=TARGET)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        tampered = copy.deepcopy(r_b)
        tampered["rationale"] = "changed after signing"
        with self.assertRaises(NovaError):
            build_review_report([r_a, tampered], target_digest=TARGET)

    def test_panel_size_limit_and_summary(self):
        reviews = []
        for index in range(33):
            reviews.append(
                review(
                    f"r-{index}",
                    {"agent": f"reviewer-{index}", "model": f"vendor/model-{index}"},
                    "approve",
                )
            )
        with self.assertRaises(NovaError):
            build_review_report(reviews, target_digest=TARGET)
        ok = build_review_report(reviews[:3], target_digest=TARGET)
        self.assertEqual(ok["decision"], "approved")
        self.assertEqual(ok["agreeing_pairs"], 3)
        self.assertEqual(ok["disagreeing_pairs"], 0)
        summary = review_summary()
        self.assertEqual(summary["review_format"], REVIEW_FORMAT)
        self.assertEqual(summary["report_format"], REPORT_FORMAT)
        self.assertEqual(summary["verdicts"], list(VERDICTS))
        self.assertEqual(summary["findings"]["severities"], list(FINDING_SEVERITIES))
        self.assertEqual(summary["findings"]["blocking_severities"], ["blocker", "major"])
        self.assertIn("not authenticated", " ".join(summary["non_claims"]))
        self.assertEqual(json.loads(json.dumps(summary)), summary)


if __name__ == "__main__":
    unittest.main()
