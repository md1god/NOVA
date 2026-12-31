import unittest
from pathlib import Path

from nova.core import execute_module, validate_module
from nova.errors import NovaError


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "formal" / "core-semantics.md"


def mod(nodes, outputs, graph_name="main"):
    return {
        "format": "nova.graph/0.1",
        "module": "m",
        "graphs": [{"name": graph_name, "nodes": nodes, "outputs": outputs}],
    }


def const(node_id, value, typ="i32"):
    return {"id": node_id, "op": "core.const", "version": 1, "attributes": {"value": value}, "outputs": {"value": typ}}


def inp(node_id, typ="i32"):
    return {"id": node_id, "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": typ}}


def binop(node_id, op, left, right, out="i32"):
    return {"id": node_id, "op": op, "version": 1, "inputs": {"left": left, "right": right}, "outputs": {"value": out}}


def unop(node_id, op, value, out="bool"):
    return {"id": node_id, "op": op, "version": 1, "inputs": {"value": value}, "outputs": {"value": out}}


class FormalSemanticsDocTests(unittest.TestCase):
    def test_doc_exists_and_has_required_sections(self):
        self.assertTrue(DOC.exists())
        text = DOC.read_text(encoding="utf-8")
        for needle in [
            "nova.core-semantics/0.1",
            "stable subset v0",
            "## 3. Evaluation model",
            "## 4. Operational rules (selected subset)",
            "core.i32.div.checked",
            "core.i32.rem.checked",
            "core.bool.select",
            "nova.execution.overflow",
            "nova.execution.divide_by_zero",
            "nova.validation.invalid_input",
            "deterministic topological order",
            "mechanized proof",
        ]:
            self.assertIn(needle, text)


class SemanticsSubsetExecutionTests(unittest.TestCase):
    def test_const_input_bool_and_select(self):
        m = mod(
            [
                inp("x", "i32"),
                const("t", 10),
                const("f", 20),
                const("flag", True, "bool"),
                {"id": "sel", "op": "core.bool.select", "version": 1,
                 "inputs": {"condition": "flag.value", "if_true": "t.value", "if_false": "f.value"},
                 "outputs": {"value": "i32"}},
                binop("sum", "core.i32.add.checked", "sel.value", "x.value"),
            ],
            {"out": "sum.value"},
        )
        self.assertEqual(execute_module(m, inputs={"x": 5}), {"out": 15})
        # deterministic
        self.assertEqual(execute_module(m, inputs={"x": 5}), {"out": 15})

    def test_bool_ops(self):
        m = mod(
            [
                const("a", True, "bool"),
                const("b", False, "bool"),
                binop("and", "core.bool.and", "a.value", "b.value", "bool"),
                binop("or", "core.bool.or", "a.value", "b.value", "bool"),
                unop("not", "core.bool.not", "b.value", "bool"),
            ],
            {"and": "and.value", "or": "or.value", "not": "not.value"},
        )
        self.assertEqual(execute_module(m), {"and": False, "or": True, "not": True})

    def test_checked_arithmetic_and_compare(self):
        m = mod(
            [
                const("a", 7),
                const("b", 3),
                binop("add", "core.i32.add.checked", "a.value", "b.value"),
                binop("sub", "core.i32.sub.checked", "a.value", "b.value"),
                binop("mul", "core.i32.mul.checked", "a.value", "b.value"),
                binop("div", "core.i32.div.checked", "a.value", "b.value"),
                binop("rem", "core.i32.rem.checked", "a.value", "b.value"),
                binop("lt", "core.i32.lt", "b.value", "a.value", "bool"),
                binop("eq", "core.i32.eq", "a.value", "a.value", "bool"),
            ],
            {"add": "add.value", "sub": "sub.value", "mul": "mul.value", "div": "div.value", "rem": "rem.value", "lt": "lt.value", "eq": "eq.value"},
        )
        self.assertEqual(
            execute_module(m),
            {"add": 10, "sub": 4, "mul": 21, "div": 2, "rem": 1, "lt": True, "eq": True},
        )

    def test_wrapping_arithmetic(self):
        m = mod(
            [
                const("max", 2**31 - 1),
                const("one", 1),
                const("min", -(2**31)),
                binop("add", "core.i32.add.wrapping", "max.value", "one.value"),
                binop("sub", "core.i32.sub.wrapping", "min.value", "one.value"),
                binop("mul", "core.i32.mul.wrapping", "max.value", "one.value"),
            ],
            {"add": "add.value", "sub": "sub.value", "mul": "mul.value"},
        )
        self.assertEqual(execute_module(m), {"add": -(2**31), "sub": 2**31 - 1, "mul": 2**31 - 1})

    def test_error_codes_for_overflow_divzero_and_validation(self):
        overflow = mod(
            [const("a", 2**31 - 1), const("b", 1), binop("x", "core.i32.add.checked", "a.value", "b.value")],
            {"x": "x.value"},
        )
        with self.assertRaises(NovaError) as ctx:
            execute_module(overflow)
        self.assertEqual(ctx.exception.code, "nova.execution.overflow")
        self.assertEqual(getattr(ctx.exception.category, "value", ctx.exception.category), "execution")

        div0 = mod(
            [const("a", 1), const("b", 0), binop("x", "core.i32.div.checked", "a.value", "b.value")],
            {"x": "x.value"},
        )
        with self.assertRaises(NovaError) as ctx:
            execute_module(div0)
        self.assertEqual(ctx.exception.code, "nova.execution.divide_by_zero")

        rem_min = mod(
            [const("a", -(2**31)), const("b", -1), binop("x", "core.i32.rem.checked", "a.value", "b.value")],
            {"x": "x.value"},
        )
        self.assertEqual(execute_module(rem_min), {"x": 0})

        bad = {"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": [], "outputs": {}, "extra": 1}]}
        with self.assertRaises(NovaError) as ctx:
            validate_module(bad)
        self.assertEqual(ctx.exception.code, "nova.validation.error")

    def test_pure_ops_reject_capability(self):
        bad = mod(
            [
                {
                    "id": "a", "op": "core.const", "version": 1,
                    "attributes": {"value": 1}, "outputs": {"value": "i32"},
                    "capability": "x",
                }
            ],
            {"x": "a.value"},
        )
        with self.assertRaises(NovaError) as ctx:
            validate_module(bad)
        self.assertIn("pure", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
