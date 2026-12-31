import copy
import hashlib
import json
import unittest

from nova.agent_artifacts import make_artifact
from nova.agent_protocol import canonical_json_bytes
from nova.agents.skills import (
    CODE_KINDS,
    EVIDENCE_KINDS,
    EVIDENCE_REPORT_FORMAT,
    PACKET_FORMAT,
    SKILL_FORMAT,
    builtin_skill,
    builtin_skill_names,
    check_evidence_packet,
    make_evidence_packet,
    make_skill,
    skill_digest,
    skills_summary,
    validate_packet,
    validate_skill,
)
from nova.errors import ErrorCategory, ErrorCode, NovaError

PRODUCER = {"name": "nova-test", "version": "0.1.0"}
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
DIGEST_C = "c" * 64
DIGEST_D = "d" * 64


def patch_artifact(artifact_id="patch-1", after=DIGEST_B):
    return make_artifact(
        "patch",
        artifact_id,
        {
            "baseDigest": DIGEST_A,
            "entries": [
                {
                    "path": "src/nova/agent_skills.py",
                    "change": "added",
                    "afterDigest": after,
                }
            ],
        },
        producer=PRODUCER,
    )


def tests_artifact(artifact_id="tests-1", passed=5, failed=0, skipped=0, unsupported=0, status=None):
    if status is None:
        status = "passed" if failed == 0 and passed > 0 else ("failed" if failed > 0 else "error")
    return make_artifact(
        "tests",
        artifact_id,
        {
            "command": ["python3", "-m", "unittest", "tests.test_agent_skills"],
            "status": status,
            "counts": {
                "total": passed + failed + skipped + unsupported,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "unsupported": unsupported,
            },
            "logDigest": DIGEST_C,
        },
        producer=PRODUCER,
    )


def receipt_artifact(artifact_id="receipt-1"):
    return make_artifact(
        "receipt",
        artifact_id,
        {"receiptFormat": "nova.receipt/0.3", "receiptDigest": DIGEST_A, "summary": "replayed"},
        producer=PRODUCER,
    )


def source_artifact(artifact_id="source-1"):
    return make_artifact(
        "source",
        artifact_id,
        {"path": "src/nova/agent_skills.py", "language": "python", "contentDigest": DIGEST_A, "byteLength": 1200},
        producer=PRODUCER,
    )


def core_artifact(artifact_id="core-1"):
    return make_artifact(
        "core",
        artifact_id,
        {"graphFormat": "nova.graph/0.1", "moduleDigest": DIGEST_A, "graphs": ["main"], "operations": ["core.i32.add"]},
        producer=PRODUCER,
    )


def proof_artifact(artifact_id="proof-1"):
    return make_artifact(
        "proof",
        artifact_id,
        {"proofFormat": "nova.proof-artifact/0.1", "proofDigest": DIGEST_D, "formalStatus": "candidate"},
        producer=PRODUCER,
    )


def diagnostics_artifact(artifact_id="diag-1"):
    return make_artifact("diagnostics", artifact_id, {"diagnostics": []}, producer=PRODUCER)


def sample_skill(**overrides):
    base = {
        "name": "close-task",
        "version": "0.1.0",
        "description": "Close a task with code, tests, and evidence.",
        "required_kinds": ["patch", "tests"],
        "evidence_kinds": ["proof", "receipt"],
        "min_tests_passed": 1,
        "instructions": ["Change the code.", "Run tests.", "Attach evidence."],
    }
    base.update(overrides)
    return make_skill(**base)


class SkillManifestTests(unittest.TestCase):
    def test_make_validate_roundtrip_and_digest(self):
        skill = sample_skill(required_kinds=["tests", "patch"], evidence_kinds=["receipt", "proof"])
        self.assertEqual(skill["format"], SKILL_FORMAT)
        self.assertEqual(skill["requiredKinds"], ["patch", "tests"])
        self.assertEqual(skill["evidenceKinds"], ["proof", "receipt"])
        self.assertEqual(validate_skill(skill), skill)
        digest = skill_digest(skill)
        self.assertEqual(len(digest), 64)
        self.assertEqual(digest, hashlib.sha256(canonical_json_bytes(skill)).hexdigest())
        copy_of = validate_skill(skill)
        copy_of["instructions"].append("extra")
        self.assertEqual(len(skill["instructions"]), 3)
        changed = sample_skill(instructions=["Different instruction."])
        self.assertNotEqual(skill_digest(changed), digest)
        changed_version = sample_skill(version="0.2.0")
        self.assertNotEqual(skill_digest(changed_version), digest)
        self.assertEqual(json.loads(json.dumps(skill)), skill)

    def test_builtin_skills_are_valid_and_copied(self):
        self.assertEqual(builtin_skill_names(), ["add-feature", "close-task", "fix-bug"])
        for name in builtin_skill_names():
            skill = builtin_skill(name)
            self.assertEqual(validate_skill(skill), skill)
            self.assertEqual(skill["name"], name)
            self.assertIn("tests", skill["requiredKinds"])
            self.assertTrue(any(kind in CODE_KINDS for kind in skill["requiredKinds"]))
            self.assertTrue(all(kind in EVIDENCE_KINDS for kind in skill["evidenceKinds"]))
        close = builtin_skill("close-task")
        close["requiredKinds"].append("core")
        self.assertEqual(builtin_skill("close-task")["requiredKinds"], ["patch", "tests"])
        with self.assertRaises(NovaError):
            builtin_skill("unknown")
        with self.assertRaises(NovaError):
            builtin_skill(["close-task"])

    def test_skill_validation_rejects_bad_fields(self):
        base = sample_skill()
        with self.assertRaises(NovaError):
            validate_skill([])
        with self.assertRaises(NovaError):
            validate_skill({**base, "format": "nova.agent-skill/9.9"})
        with self.assertRaises(NovaError):
            validate_skill({k: v for k, v in base.items() if k != "version"})
        with self.assertRaises(NovaError):
            validate_skill({**base, "extra": 1})
        bad_mutations = [
            {"name": "CloseTask"},
            {"name": "a_b"},
            {"name": "a" * 65},
            {"name": ""},
            {"version": "1.0"},
            {"version": "v1.0.0"},
            {"version": "01.0.0"},
            {"description": ""},
            {"description": "x" * 513},
            {"description": 3},
            {"requiredKinds": []},
            {"requiredKinds": ["patch"]},
            {"requiredKinds": ["tests"]},
            {"requiredKinds": ["tests", "patch"]},
            {"requiredKinds": ["patch", "tests", "patch"]},
            {"requiredKinds": ["patch", "tests", "unknown"]},
            {"requiredKinds": ["patch", "tests", "diagnostics", "unknown"]},
            {"requiredKinds": ["task", "tests"]},
            {"evidenceKinds": []},
            {"evidenceKinds": ["receipt", "receipt"]},
            {"evidenceKinds": ["receipt", "proof"]},
            {"evidenceKinds": ["tests"]},
            {"evidenceKinds": ["patch"]},
            {"minTestsPassed": 0},
            {"minTestsPassed": -1},
            {"minTestsPassed": True},
            {"minTestsPassed": 1.5},
            {"minTestsPassed": 1_000_001},
            {"instructions": []},
            {"instructions": [""]},
            {"instructions": ["x" * 257]},
            {"instructions": [3]},
            {"instructions": ["ok"] * 17},
        ]
        for mutation in bad_mutations:
            candidate = copy.deepcopy(base)
            candidate.update(mutation)
            with self.assertRaises(NovaError, msg=str(mutation)):
                validate_skill(candidate)
        with self.assertRaises(NovaError):
            sample_skill(required_kinds=[1, 2])
        with self.assertRaises(NovaError):
            sample_skill(evidence_kinds=[{"a": 1}])
        with self.assertRaises(NovaError):
            sample_skill(required_kinds="patch,tests")
        with self.assertRaises(NovaError):
            sample_skill(instructions="run tests")
        valid = sample_skill(required_kinds=["core", "source", "tests"], evidence_kinds=["proof"], min_tests_passed=10)
        self.assertEqual(validate_skill(valid), valid)


class PacketTests(unittest.TestCase):
    def setUp(self):
        self.skill = builtin_skill("close-task")
        self.artifacts = [patch_artifact(), tests_artifact(), receipt_artifact()]

    def test_packet_roundtrip_sorting_and_digest(self):
        packet = make_evidence_packet(self.skill, "U14-6", self.artifacts, "code, tests, receipt")
        self.assertEqual(packet["format"], PACKET_FORMAT)
        self.assertEqual(packet["skill"], {"name": "close-task", "version": "0.1.0"})
        self.assertEqual(packet["skillDigest"], skill_digest(self.skill))
        self.assertEqual(packet["taskId"], "U14-6")
        self.assertEqual(
            [(a["kind"], a["artifactId"]) for a in packet["artifacts"]],
            [("patch", "patch-1"), ("receipt", "receipt-1"), ("tests", "tests-1")],
        )
        body = {key: value for key, value in packet.items() if key != "digest"}
        self.assertEqual(packet["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        self.assertEqual(validate_packet(packet), packet)
        reversed_packet = make_evidence_packet(self.skill, "U14-6", list(reversed(self.artifacts)), "code, tests, receipt")
        self.assertEqual(reversed_packet, packet)
        copy_of = validate_packet(packet)
        copy_of["summary"] = "changed"
        self.assertEqual(packet["summary"], "code, tests, receipt")
        with self.assertRaises(NovaError):
            validate_packet([])

    def test_make_packet_rejects_bad_inputs(self):
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "u14-6", self.artifacts, "bad task")
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", self.artifacts, "")
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", self.artifacts, "x" * 2049)
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", [], "empty")
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", "not a list", "bad")
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", [{"kind": "patch"}], "unvalidated artifact")
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", [patch_artifact(), patch_artifact(after=DIGEST_C)], "duplicate artifact")
        tampered_tests = copy.deepcopy(tests_artifact())
        tampered_tests["payload"]["counts"]["passed"] = 50
        with self.assertRaises(NovaError):
            make_evidence_packet(self.skill, "U14-6", [patch_artifact(), tampered_tests, receipt_artifact()], "tampered artifact")

    def test_validate_packet_rejects_field_and_digest_tampering(self):
        packet = make_evidence_packet(self.skill, "U14-6", self.artifacts, "ok")
        tampered = copy.deepcopy(packet)
        tampered["summary"] = "rewritten"
        with self.assertRaises(NovaError) as ctx:
            validate_packet(tampered)
        self.assertIn("digest", str(ctx.exception))
        for mutate in (
            lambda p: p.update(extra=1),
            lambda p: p.pop("summary"),
            lambda p: p.update(format="nova.agent-evidence-packet/9.9"),
            lambda p: p.update(skill={"name": "close-task"}),
            lambda p: p.update(skill={"name": "BadName", "version": "0.1.0"}),
            lambda p: p.update(skill={"name": "close-task", "version": "0.1"}),
            lambda p: p.update(skillDigest="ABC"),
            lambda p: p.update(taskId="u14-6"),
            lambda p: p.update(artifacts=[]),
            lambda p: p.update(artifacts="not a list"),
            lambda p: p.update(artifacts=list(reversed(p["artifacts"]))),
            lambda p: p.update(artifacts=[p["artifacts"][0], p["artifacts"][0], p["artifacts"][2]]),
            lambda p: p.update(artifacts=[p["artifacts"][0], copy.deepcopy(p["artifacts"][1]) | {"digest": "0" * 64}, p["artifacts"][2]]),
            lambda p: p.update(summary=""),
            lambda p: p.update(summary="x" * 2049),
            lambda p: p.update(summary=5),
            lambda p: p.update(digest="0" * 64),
            lambda p: p.update(digest=5),
        ):
            candidate = copy.deepcopy(packet)
            mutate(candidate)
            with self.assertRaises(NovaError, msg=str(candidate)[:160]):
                validate_packet(candidate)
        self.assertEqual(validate_packet(packet), packet)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.skill = builtin_skill("close-task")

    def assert_gate_violation(self, packet, skill=None, needle=None):
        with self.assertRaises(NovaError) as ctx:
            check_evidence_packet(packet, skill or self.skill)
        self.assertEqual(ctx.exception.code, ErrorCode.PRECONDITION_FAILED)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)
        violations = ctx.exception.payload["violations"]
        self.assertTrue(violations)
        if needle is not None:
            self.assertTrue(any(needle in item for item in violations), (needle, violations))
        return violations

    def test_gate_passes_with_code_tests_and_evidence(self):
        packet = make_evidence_packet(
            self.skill, "U14-6",
            [patch_artifact(), tests_artifact(), receipt_artifact(), diagnostics_artifact()],
            "patch, tests, receipt, diagnostics",
        )
        report = check_evidence_packet(packet, self.skill)
        self.assertEqual(report["format"], EVIDENCE_REPORT_FORMAT)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["skill"], {"name": "close-task", "version": "0.1.0"})
        self.assertEqual(report["skillDigest"], skill_digest(self.skill))
        self.assertEqual(report["taskId"], "U14-6")
        self.assertEqual(report["packetDigest"], packet["digest"])
        self.assertEqual(report["artifactCounts"], {"diagnostics": 1, "patch": 1, "receipt": 1, "tests": 1})
        self.assertEqual(report["evidenceKindsPresent"], ["receipt"])
        self.assertEqual(report["testsPassed"], 5)
        self.assertFalse(report["authenticated"])
        self.assertFalse(report["formalProof"])
        body = {key: value for key, value in report.items() if key != "digest"}
        self.assertEqual(report["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        proof_packet = make_evidence_packet(
            self.skill, "U14-6", [patch_artifact(), tests_artifact(), proof_artifact()], "patch, tests, proof"
        )
        proof_report = check_evidence_packet(proof_packet, self.skill)
        self.assertEqual(proof_report["status"], "passed")
        self.assertEqual(proof_report["evidenceKindsPresent"], ["proof"])

    def test_gate_requires_code_tests_and_evidence(self):
        no_tests = make_evidence_packet(self.skill, "U14-6", [patch_artifact(), receipt_artifact()], "no tests")
        self.assert_gate_violation(no_tests, needle="missing required artifact kind 'tests'")
        no_code = make_evidence_packet(self.skill, "U14-6", [tests_artifact(), receipt_artifact()], "no code")
        self.assert_gate_violation(no_code, needle="missing required artifact kind 'patch'")
        no_evidence = make_evidence_packet(self.skill, "U14-6", [patch_artifact(), tests_artifact()], "no evidence")
        violations = self.assert_gate_violation(no_evidence, needle="missing evidence artifact kind")
        self.assertEqual(len(violations), 1)
        only_diagnostics = make_evidence_packet(
            self.skill, "U14-6", [diagnostics_artifact()], "only diagnostics"
        )
        violations = self.assert_gate_violation(only_diagnostics)
        joined = " | ".join(violations)
        self.assertIn("missing required artifact kind 'patch'", joined)
        self.assertIn("missing required artifact kind 'tests'", joined)
        self.assertIn("missing evidence artifact kind", joined)
        self.assertIn("no tests artifact present", joined)

    def test_gate_rejects_failing_and_insufficient_tests(self):
        failing = make_evidence_packet(
            self.skill, "U14-6",
            [patch_artifact(), tests_artifact(passed=3, failed=2), receipt_artifact()],
            "failing tests",
        )
        violations = self.assert_gate_violation(failing, needle="is not passed")
        joined = " | ".join(violations)
        self.assertIn("reports 2 failed test(s)", joined)
        error_tests = make_evidence_packet(
            self.skill, "U14-6",
            [patch_artifact(), tests_artifact(passed=0, failed=0, status="error"), receipt_artifact()],
            "error tests",
        )
        violations = self.assert_gate_violation(error_tests, needle="is not passed")
        self.assertTrue(any("below minTestsPassed" in item for item in violations))
        strict = sample_skill(min_tests_passed=10)
        insufficient = make_evidence_packet(
            strict, "U14-6",
            [patch_artifact(), tests_artifact(passed=5), receipt_artifact()],
            "too few tests",
        )
        self.assert_gate_violation(insufficient, strict, needle="below minTestsPassed")
        enough = make_evidence_packet(
            strict, "U14-6",
            [patch_artifact(), tests_artifact(passed=10), receipt_artifact()],
            "enough tests",
        )
        self.assertEqual(check_evidence_packet(enough, strict)["testsPassed"], 10)
        multiple = make_evidence_packet(
            strict, "U14-6",
            [patch_artifact(), tests_artifact("tests-1", passed=5), tests_artifact("tests-2", passed=10), receipt_artifact()],
            "multiple test runs",
        )
        self.assertEqual(check_evidence_packet(multiple, strict)["testsPassed"], 10)
        one_failing = make_evidence_packet(
            strict, "U14-6",
            [patch_artifact(), tests_artifact("tests-1", passed=10), tests_artifact("tests-2", passed=1, failed=1), receipt_artifact()],
            "one failing run",
        )
        self.assert_gate_violation(one_failing, strict, needle="reports 1 failed test(s)")

    def test_gate_rejects_skill_mismatch_and_digest_mismatch(self):
        packet = make_evidence_packet(
            self.skill, "U14-6", [patch_artifact(), tests_artifact(), receipt_artifact()], "close-task packet"
        )
        fix_bug = builtin_skill("fix-bug")
        violations = self.assert_gate_violation(packet, fix_bug, needle="skill name/version mismatch")
        self.assertTrue(any("skillDigest" in item for item in violations))
        modified = copy.deepcopy(self.skill)
        modified["instructions"] = list(modified["instructions"]) + ["Extra step."]
        modified = validate_skill(modified)
        violations = self.assert_gate_violation(packet, modified, needle="skillDigest")
        self.assertEqual(len(violations), 1)
        reissued = make_evidence_packet(
            modified, "U14-6", [patch_artifact(), tests_artifact(), receipt_artifact()], "reissued"
        )
        self.assertEqual(check_evidence_packet(reissued, modified)["status"], "passed")
        with self.assertRaises(NovaError):
            check_evidence_packet(packet, {"format": "bad"})

    def test_feature_and_bugfix_builtin_policies(self):
        feature = builtin_skill("add-feature")
        full = make_evidence_packet(
            feature, "U14-6",
            [core_artifact(), source_artifact(), tests_artifact(), proof_artifact()],
            "core, source, tests, proof",
        )
        report = check_evidence_packet(full, feature)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["evidenceKindsPresent"], ["proof"])
        self.assertEqual(report["artifactCounts"], {"core": 1, "proof": 1, "source": 1, "tests": 1})
        missing_source = make_evidence_packet(
            feature, "U14-6", [core_artifact(), tests_artifact(), proof_artifact()], "no source"
        )
        self.assert_gate_violation(missing_source, feature, needle="missing required artifact kind 'source'")
        bug = builtin_skill("fix-bug")
        proof_only = make_evidence_packet(
            bug, "U14-6", [patch_artifact(), tests_artifact(), proof_artifact()], "proof only"
        )
        self.assert_gate_violation(proof_only, bug, needle="missing evidence artifact kind")
        receipt_packet = make_evidence_packet(
            bug, "U14-6", [patch_artifact(), tests_artifact(), receipt_artifact()], "receipt"
        )
        self.assertEqual(check_evidence_packet(receipt_packet, bug)["evidenceKindsPresent"], ["receipt"])

    def test_summary_and_non_claims(self):
        summary = skills_summary()
        self.assertEqual(summary["skill_format"], SKILL_FORMAT)
        self.assertEqual(summary["packet_format"], PACKET_FORMAT)
        self.assertEqual(summary["report_format"], EVIDENCE_REPORT_FORMAT)
        self.assertEqual(summary["builtin_skills"], ["add-feature", "close-task", "fix-bug"])
        self.assertEqual(summary["code_kinds"], list(CODE_KINDS))
        self.assertEqual(summary["evidence_kinds"], list(EVIDENCE_KINDS))
        joined = " ".join(summary["non_claims"])
        self.assertIn("not authentication", joined)
        self.assertIn("not proof", joined)
        self.assertEqual(json.loads(json.dumps(summary)), summary)


if __name__ == "__main__":
    unittest.main()
