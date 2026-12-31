import base64
import hashlib
import json
import unittest
from unittest.mock import patch

from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.proof_checker import check_proof, check_proof_artifact
from nova.proof_artifact import proof_artifact_report


def atom(name):
    return {"atom": name}


def assumption(name):
    return {"rule": "assumption", "id": name}


def payload(language, raw):
    return {
        "language": language,
        "version": "0.1",
        "encoding": "base64",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "data": base64.b64encode(raw).decode("ascii"),
    }


def proof_payload(raw, *, fmt="nova.proof-term"):
    return {
        "format": fmt,
        "version": "0.1",
        "encoding": "base64",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "data": base64.b64encode(raw).decode("ascii"),
    }


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def artifact(proposition, proof, assumptions=None):
    return {
        "format": "nova.proof-artifact/0.1",
        "claim_kind": "functional-correctness",
        "subject": {
            "module_format": "nova.graph/0.1",
            "module_sha256": "a" * 64,
            "core_semantic_version": "0.1",
            "graph": "main",
            "operations": [{"id": "core.i32.eq", "semantic_version": "1"}],
        },
        "proposition": payload("nova.proposition", canonical(proposition)),
        "assumptions": [
            {
                "id": name,
                "kind": "external-contract",
                "statement": payload("nova.assumption", canonical(formula)),
                "source": "docs/contracts/test.md",
            }
            for name, formula in (assumptions or {}).items()
        ],
        "proof": proof_payload(canonical(proof)),
        "producer": {"tool": "proof-checker-tests", "version": "0.1"},
    }


class BoundedPropositionalKernelTests(unittest.TestCase):
    def test_implication_identity(self):
        proposition = {"implies": [atom("P"), atom("P")]}
        proof = {
            "rule": "imp_intro",
            "assumption": {"id": "P1", "proposition": atom("P")},
            "body": assumption("P1"),
        }
        result = check_proof(proposition, {}, proof)
        self.assertEqual(result["status"], "checked")
        self.assertEqual(result["checker"]["id"], "nova.propositional-kernel")
        self.assertEqual(result["assumption_count"], 0)
        self.assertEqual(result["proof_nodes"], 2)

    def test_modus_ponens_from_explicit_assumptions(self):
        assumptions = {
            "IMP": {"implies": [atom("P"), atom("Q")]},
            "P1": atom("P"),
        }
        proof = {
            "rule": "imp_elim",
            "function": assumption("IMP"),
            "argument": assumption("P1"),
        }
        result = check_proof(atom("Q"), assumptions, proof)
        self.assertEqual(result["status"], "checked")
        self.assertEqual(result["assumption_count"], 2)

    def test_conjunction_introduction_and_elimination(self):
        assumptions = {"A1": atom("A"), "B1": atom("B")}
        pair = {
            "rule": "and_intro",
            "left": assumption("A1"),
            "right": assumption("B1"),
        }
        result = check_proof({"and": [atom("A"), atom("B")]}, assumptions, pair)
        self.assertEqual(result["status"], "checked")
        self.assertTrue(check_proof(atom("A"), assumptions, {
            "rule": "and_elim_left", "pair": pair
        })["status"] == "checked")
        self.assertTrue(check_proof(atom("B"), assumptions, {
            "rule": "and_elim_right", "pair": pair
        })["status"] == "checked")

    def test_disjunction_elimination_requires_both_branches_to_agree(self):
        assumptions = {"EITHER": {"or": [atom("A"), atom("B")]}, "C": atom("C")}
        proof = {
            "rule": "or_elim",
            "proof": assumption("EITHER"),
            "left_case": {
                "assumption": {"id": "LEFT", "proposition": atom("A")},
                "body": assumption("C"),
            },
            "right_case": {
                "assumption": {"id": "RIGHT", "proposition": atom("B")},
                "body": assumption("C"),
            },
        }
        self.assertEqual(check_proof(atom("C"), assumptions, proof)["status"], "checked")
        bad = json.loads(json.dumps(proof))
        bad["right_case"]["body"] = assumption("RIGHT")
        with self.assertRaises(NovaError):
            check_proof(atom("C"), assumptions, bad)

    def test_or_introduction_and_false_elimination(self):
        assumptions = {"A1": atom("A"), "B1": atom("B"), "F": {"false": True}}
        left = check_proof({"or": [atom("A"), atom("B")]}, assumptions, {
            "rule": "or_intro_left", "proof": assumption("A1"), "right": atom("B")
        })
        right = check_proof({"or": [atom("A"), atom("B")]}, assumptions, {
            "rule": "or_intro_right", "left": atom("A"), "proof": assumption("B1")
        })
        absurd = check_proof(atom("Anything"), assumptions, {
            "rule": "false_elim", "proof": assumption("F"), "target": atom("Anything")
        })
        self.assertEqual((left["status"], right["status"], absurd["status"]),
                         ("checked", "checked", "checked"))

    def test_free_assumptions_and_wrong_conclusions_are_rejected(self):
        with self.assertRaises(NovaError) as caught:
            check_proof(atom("P"), {}, assumption("MISSING"))
        self.assertEqual(caught.exception.code, ErrorCode.INVALID_INPUT)
        with self.assertRaises(NovaError):
            check_proof(atom("Q"), {"P1": atom("P")}, assumption("P1"))

    def test_assumption_scope_cannot_shadow_an_outer_identifier(self):
        proof = {
            "rule": "imp_intro",
            "assumption": {"id": "P1", "proposition": atom("Q")},
            "body": assumption("P1"),
        }
        with self.assertRaises(NovaError):
            check_proof({"implies": [atom("Q"), atom("Q")]}, {"P1": atom("P")}, proof)

    def test_unknown_rules_are_explicitly_unsupported(self):
        with self.assertRaises(NovaError) as caught:
            check_proof(atom("P"), {}, {"rule": "arithmetic-reflection"})
        self.assertEqual(caught.exception.code, ErrorCode.UNSUPPORTED_OPERATION)
        self.assertEqual(caught.exception.category, ErrorCategory.UNSUPPORTED)

    def test_duplicate_json_fields_and_noncanonical_payloads_are_rejected(self):
        malformed = b'{"rule":"assumption","id":"P1","id":"P2"}'
        value = artifact(atom("P"), {"rule": "assumption", "id": "P1"}, {"P1": atom("P")})
        value["proof"] = proof_payload(malformed)
        with self.assertRaises(NovaError):
            check_proof_artifact(value)
        noncanonical = b'{ "rule":"assumption","id":"P1" }'
        value["proof"] = proof_payload(noncanonical)
        with self.assertRaises(NovaError):
            check_proof_artifact(value)

    def test_artifact_report_marks_only_the_bounded_derivation_checked(self):
        proposition = {"implies": [atom("P"), atom("P")]}
        proof = {
            "rule": "imp_intro",
            "assumption": {"id": "P1", "proposition": atom("P")},
            "body": assumption("P1"),
        }
        value = artifact(proposition, proof)
        checked = check_proof_artifact(value)
        self.assertEqual(checked["status"], "checked")
        report = proof_artifact_report(value)
        self.assertEqual(report["formal_status"], "incomplete")
        self.assertEqual(report["proof_check"]["status"], "checked")
        self.assertEqual(report["checker"]["id"], "nova.propositional-kernel")
        self.assertIn("does not establish", report["reason"])

    def test_artifact_report_does_not_confuse_bad_or_unsupported_terms_with_proofs(self):
        value = artifact(atom("P"), {"rule": "assumption", "id": "MISSING"})
        rejected = proof_artifact_report(value)
        self.assertEqual(rejected["formal_status"], "incomplete")
        self.assertEqual(rejected["proof_check"]["status"], "rejected")

        value["proof"] = proof_payload(b"not a proof term", fmt="candidate.binary")
        unsupported = proof_artifact_report(value)
        self.assertEqual(unsupported["proof_check"]["status"], "unsupported")

    def test_proof_node_budget_is_enforced(self):
        proof = assumption("P1")
        with patch("nova.proof_checker.MAX_PROOF_NODES", 0):
            with self.assertRaises(NovaError):
                check_proof(atom("P"), {"P1": atom("P")}, proof)

    def test_formula_depth_budget_is_enforced(self):
        formula = atom("P")
        for _ in range(5):
            formula = {"and": [atom("P"), formula]}
        with patch("nova.proof_checker.MAX_FORMULA_DEPTH", 3):
            with self.assertRaises(NovaError):
                check_proof(formula, {}, {
                    "rule": "imp_intro",
                    "assumption": {"id": "P1", "proposition": atom("P")},
                    "body": assumption("P1"),
                })



class ProofShimTests(unittest.TestCase):
    def test_summarize_result(self):
        from nova.proof import summarize_result
        result = check_proof({"implies": [atom("P"), atom("P")]}, {}, {
            "rule": "imp_intro",
            "assumption": {"id": "P1", "proposition": atom("P")},
            "body": assumption("P1"),
        })
        self.assertEqual(summarize_result(result), {"status": "checked", "assumption_count": 0, "proof_nodes": 2})


    def test_cli_e2e_proof_check(self):
        import json, subprocess, sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        proof = {
            "proposition": {"implies": [atom("P"), atom("P")]},
            "assumptions": {},
            "proof": {"rule": "imp_intro", "assumption": {"id": "P1", "proposition": atom("P")}, "body": assumption("P1")}
        }
        f = root / '.tmp-proof.json'
        f.write_text(json.dumps(proof))
        try:
            p = subprocess.run([sys.executable, str(root/'tools/nova_proof_check.py'), str(f)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout+p.stderr)
            r = json.loads(p.stdout)
            self.assertEqual(r['status'], 'checked')
        finally:
            f.unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()
