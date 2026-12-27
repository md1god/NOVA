import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from nova.contracts import contract_report, main
from unittest.mock import patch
from nova.text import parse_text


def report(body, extra_inputs=""):
    return contract_report(parse_text(
        "module m\ngraph g {\n"
        + extra_inputs
        + " input n: i32\n zero: i32 = const 0\n"
        + body
        + " out r = n\n}\n"
    ))[0]


class StaticContractProof(unittest.TestCase):
    def test_literal_true_ensure_is_proven_and_false_is_disproven(self):
        good = report(" yes: bool = const true\n ensure yes\n")
        self.assertEqual(good["proof"]["status"], "proven")
        self.assertEqual(good["proof"]["ensures"], {"yes": "proven"})
        bad = report(" no: bool = const false\n ensure no\n")
        self.assertEqual(bad["proof"]["status"], "disproven")
        self.assertEqual(bad["proof"]["ensures"], {"no": "disproven"})

    def test_precondition_refines_input_interval(self):
        got = report(
            " gt: bool = core.i32.gt(left: n, right: zero)\n require gt\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n"
        )
        self.assertEqual(got["proof"]["status"], "proven")
        self.assertEqual(got["proof"]["requires"], {"gt": "proven"})
        self.assertEqual(got["proof"]["ensures"], {"ge": "proven"})

    def test_without_precondition_bound_is_not_proven(self):
        got = report(" ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n")
        self.assertEqual(got["proof"]["status"], "unproved")
        self.assertEqual(got["proof"]["ensures"], {"ge": "unproved"})

    def test_equality_precondition_proves_both_bounds(self):
        got = report(
            " five: i32 = const 5\n eq: bool = core.i32.eq(left: n, right: five)\n require eq\n"
            " ge: bool = core.i32.ge(left: n, right: five)\n"
            " le: bool = core.i32.le(left: n, right: five)\n ensure ge\n ensure le\n"
        )
        self.assertEqual(got["proof"]["status"], "proven")
        self.assertEqual(got["proof"]["ensures"], {"ge": "proven", "le": "proven"})

    def test_boolean_connectives_extract_only_sound_constraints(self):
        got = report(
            " ten: i32 = const 10\n twenty: i32 = const 20\n"
            " low: bool = core.i32.ge(left: n, right: ten)\n"
            " high: bool = core.i32.le(left: n, right: twenty)\n"
            " both: bool = core.bool.and(left: low, right: high)\n require both\n"
            " ensure low\n ensure high\n"
        )
        self.assertEqual(got["proof"]["status"], "proven")
        negated = report(
            " lt: bool = core.i32.lt(left: n, right: zero)\n"
            " ok: bool = core.bool.not(value: lt)\n require ok\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n"
        )
        self.assertEqual(negated["proof"]["status"], "proven")

    def test_bounded_checked_addition_is_proven_but_overflow_is_not(self):
        bounded = report(
            " ten: i32 = const 10\n one: i32 = const 1\n"
            " low: bool = core.i32.ge(left: n, right: zero)\n"
            " high: bool = core.i32.le(left: n, right: ten)\n"
            " both: bool = core.bool.and(left: low, right: high)\n require both\n"
            " total: i32 = core.i32.add.checked(left: n, right: one)\n"
            " pos: bool = core.i32.gt(left: total, right: zero)\n ensure pos\n"
        )
        self.assertEqual(bounded["proof"]["status"], "proven")
        unbounded = report(
            " one: i32 = const 1\n"
            " low: bool = core.i32.ge(left: n, right: zero)\n require low\n"
            " total: i32 = core.i32.add.checked(left: n, right: one)\n"
            " pos: bool = core.i32.gt(left: total, right: zero)\n ensure pos\n"
        )
        self.assertEqual(unbounded["proof"]["status"], "unproved")

    def test_computed_false_ensure_is_disproven(self):
        got = report(
            " twenty: i32 = const 20\n"
            " gt: bool = core.i32.gt(left: n, right: twenty)\n require gt\n"
            " le: bool = core.i32.le(left: n, right: twenty)\n ensure le\n"
        )
        self.assertEqual(got["proof"]["status"], "disproven")
        self.assertEqual(got["proof"]["ensures"], {"le": "disproven"})

    def test_contradictory_preconditions_are_vacuous(self):
        got = report(
            " five: i32 = const 5\n three: i32 = const 3\n"
            " high: bool = core.i32.gt(left: n, right: five)\n"
            " low: bool = core.i32.lt(left: n, right: three)\n"
            " require high\n require low\n ensure high\n"
        )
        self.assertEqual(got["proof"]["status"], "vacuous")
        self.assertEqual(got["proof"]["ensures"], {"high": "vacuous"})

    def test_literal_false_precondition_is_vacuous(self):
        got = report(" never: bool = const false\n require never\n ensure never\n")
        self.assertEqual(got["proof"]["requires"], {"never": "contradiction"})
        self.assertEqual(got["proof"]["status"], "vacuous")

    def test_unknown_and_unsupported_types_fail_closed_as_unproved(self):
        got = contract_report(parse_text(
            "module m\ngraph g {\n input flag: bool\n ensure flag\n out r = flag\n}\n"
        ))[0]
        self.assertEqual(got["proof"]["status"], "unproved")
        unsupported = contract_report(parse_text(
            "module m\ngraph g {\n input x: i64\n zero: i64 = const 0\n"
            " ok: bool = core.i64.eq(left: x, right: zero)\n ensure ok\n out r = x\n}\n"
        ))[0]
        self.assertEqual(unsupported["proof"]["status"], "unproved")

    def test_cli_reports_proof_status(self):
        module = parse_text(
            "module m\ngraph g {\n input n: i32\n zero: i32 = const 0\n"
            " gt: bool = core.i32.gt(left: n, right: zero)\n require gt\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n out r = n\n}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "module.json"
            path.write_text(json.dumps(module), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main([str(path)])
        self.assertEqual(code, 0)
        self.assertIn("has-ensures proof=proven", out.getvalue())


    def test_deep_boolean_precondition_does_not_use_python_recursion(self):
        module = parse_text(
            "module m\ngraph g {\n input n: i32\n zero: i32 = const 0\n"
            " positive: bool = core.i32.gt(left: n, right: zero)\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n out r = n\n}\n"
        )
        graph = module["graphs"][0]
        previous = "positive"
        for index in range(1_200):
            node_id = f"negate_{index}"
            graph["nodes"].append({
                "id": node_id,
                "op": "core.bool.not",
                "version": 1,
                "inputs": {"value": f"{previous}.value"},
                "outputs": {"value": "bool"},
            })
            previous = node_id
        graph["requires"] = [previous]
        got = contract_report(module)[0]
        self.assertEqual(got["proof"]["status"], "proven")
        self.assertEqual(got["proof"]["requires"], {previous: "proven"})

    def test_shared_boolean_dag_is_visited_once_per_polarity(self):
        module = parse_text(
            "module m\ngraph g {\n input n: i32\n zero: i32 = const 0\n"
            " positive: bool = core.i32.gt(left: n, right: zero)\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\n ensure ge\n out r = n\n}\n"
        )
        graph = module["graphs"][0]
        previous = "positive"
        for index in range(80):
            node_id = f"shared_{index}"
            graph["nodes"].append({
                "id": node_id,
                "op": "core.bool.and",
                "version": 1,
                "inputs": {"left": f"{previous}.value", "right": f"{previous}.value"},
                "outputs": {"value": "bool"},
            })
            previous = node_id
        graph["requires"] = [previous]
        got = contract_report(module)[0]
        self.assertEqual(got["proof"]["status"], "proven")
        self.assertEqual(got["proof"]["requires"], {previous: "proven"})


    def test_shared_precondition_nodes_are_processed_once_across_roots(self):
        module = parse_text(
            "module m\\ngraph g {\\n input n: i32\\n zero: i32 = const 0\\n"
            " positive: bool = core.i32.gt(left: n, right: zero)\\n"
            " ge: bool = core.i32.ge(left: n, right: zero)\\n ensure ge\\n out r = n\\n}\\n"
        )
        graph = module["graphs"][0]
        roots = []
        for index in range(64):
            node_id = f"root_{index}"
            graph["nodes"].append({
                "id": node_id,
                "op": "core.bool.and",
                "version": 1,
                "inputs": {"left": "positive.value", "right": "positive.value"},
                "outputs": {"value": "bool"},
            })
            roots.append(node_id)
        graph["requires"] = roots
        with patch("nova.contracts._apply_constraint", wraps=__import__(
            "nova.contracts", fromlist=["_apply_constraint"]
        )._apply_constraint) as apply_constraint:
            got = contract_report(module)[0]
        self.assertEqual(apply_constraint.call_count, 1)
        self.assertEqual(got["proof"]["status"], "proven")


if __name__ == "__main__":
    unittest.main()
