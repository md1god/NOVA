import json
import shutil
import unittest

from nova.core import NovaError, execute_module, validate_module
from nova.errors import ErrorCode
from nova.formatter import format_text
from nova.native import NativeUnsupported, compile_graph as native_compile
from nova.pybackend import compile_graph as py_compile
from nova.text import parse_text
from nova.wasm import WasmUnsupported, compile_graph as wasm_compile

MONTH = """module months
graph main {
  input month: i32 in 1..12 as Month
  one: i32 = const 1
  next: i32 = core.i32.add.checked(left: month, right: one)
  out next = next
}
"""
CONST_OK = """graph main {
  m: i32 = const 5 in 1..12 as Month
  out m = m
}
"""
CONST_BAD = CONST_OK.replace("const 5", "const 13")


class RefinementSyntaxTest(unittest.TestCase):
    def test_text_parses_to_a_refinement_attribute(self):
        node = parse_text(MONTH)["graphs"][0]["nodes"][0]
        self.assertEqual(node["attributes"], {"refinement": {"name": "Month", "min": 1, "max": 12}})
        self.assertEqual(node["outputs"], {"value": "i32"})

    def test_input_inside_the_range_runs(self):
        self.assertEqual(execute_module(parse_text(MONTH), inputs={"month": 11}), {"next": 12})

    def test_input_outside_the_range_is_a_typed_error_and_boundaries_hold(self):
        module = parse_text(MONTH)
        for ok in (1, 12):
            execute_module(module, inputs={"month": ok})
        for bad in (0, 13, -1, 2**31 - 1):
            with self.assertRaises(NovaError) as ctx:
                execute_module(module, inputs={"month": bad})
            self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
            self.assertEqual(ctx.exception.payload["type"], "Month")

    def test_wrong_runtime_type_is_still_rejected_before_the_range(self):
        for bad in (True, 1.0, "3", None):
            with self.assertRaises(NovaError):
                execute_module(parse_text(MONTH), inputs={"month": bad})

    def test_constant_inside_range_is_accepted_and_outside_is_rejected_at_validation(self):
        self.assertEqual(execute_module(parse_text(CONST_OK)), {"m": 5})
        with self.assertRaises(NovaError):
            validate_module(parse_text(CONST_BAD))

    def test_invalid_declarations_are_rejected(self):
        for source in (
            "graph main {\n  input m: f64 in 1..12 as Month\n  out m = m\n}\n",    # base not integer
            "graph main {\n  input m: bool in 1..12 as Month\n  out m = m\n}\n",
            "graph main {\n  input m: i32 in 12..1 as Month\n  out m = m\n}\n",    # empty range
            "graph main {\n  input m: i32 in 1..99999999999 as Month\n  out m = m\n}\n",  # outside i32
            "graph main {\n  input m: i32 in 1..12 as 9bad\n  out m = m\n}\n",
        ):
            with self.assertRaises(NovaError, msg=source):
                validate_module(parse_text(source))

    def test_unknown_refinement_fields_and_extra_attributes_are_rejected(self):
        module = parse_text(MONTH)
        module["graphs"][0]["nodes"][0]["attributes"]["refinement"]["extra"] = 1
        with self.assertRaises(NovaError):
            validate_module(module)
        module = parse_text(MONTH)
        module["graphs"][0]["nodes"][0]["attributes"]["other"] = 1
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_plain_inputs_and_consts_are_unchanged(self):
        module = parse_text("graph main {\n  input a: i32\n  c: i32 = const 3\n  out a = a\n}\n")
        self.assertEqual(module["graphs"][0]["nodes"][0]["attributes"], {})
        self.assertEqual(module["graphs"][0]["nodes"][1]["attributes"], {"value": 3})

    def test_formatter_keeps_the_refinement(self):
        once = format_text(MONTH)
        self.assertIn("in 1..12 as Month", once)
        self.assertEqual(format_text(once), once)

    def test_python_backend_enforces_like_the_interpreter(self):
        module = parse_text(MONTH)
        compiled = py_compile(module)
        self.assertEqual(compiled.run(inputs={"month": 11}), {"next": 12})
        for bad in (0, 13, -1):
            with self.assertRaises(NovaError) as ctx:
                compiled.run(inputs={"month": bad})
            self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
            with self.assertRaises(NovaError) as ref:
                execute_module(module, inputs={"month": bad})
            self.assertEqual(str(ctx.exception), str(ref.exception))
        self.assertEqual(py_compile(parse_text(CONST_OK)).run(), execute_module(parse_text(CONST_OK)))

    def test_wasm_and_native_reject_explicitly_never_ignore(self):
        for source in (MONTH, CONST_OK):
            module = parse_text(source)
            for compile_graph, error in ((wasm_compile, WasmUnsupported), (native_compile, NativeUnsupported)):
                with self.assertRaises(error) as ctx:
                    compile_graph(module)
                self.assertTrue(ctx.exception.unsupported_by_backend)
                self.assertIn("refinement", str(ctx.exception))

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_browser_verifier_checks_refinement_domain(self):
        # The browser verifier must enforce the same refinement domain as Core:
        # valid refined receipts verify; out-of-domain forged values fail.
        from test_browser_verifier import run_js
        from nova.receipt import digest, make_receipt
        receipt = make_receipt(parse_text(MONTH), inputs={"month": 11})
        bad = dict(receipt)
        bad["inputs"] = {"month": 13}
        bad["digests"] = dict(receipt["digests"])
        bad["digests"]["inputs"] = digest(bad["inputs"])
        bad["result"] = {"month": 13}
        bad["digests"]["result"] = digest(bad["result"])
        verdicts = run_js({"refined_ok": receipt, "refined_bad": bad})
        self.assertEqual(verdicts["refined_ok"], "verified")
        self.assertEqual(verdicts["refined_bad"], "failed")




class RefinementIdentityTests(unittest.TestCase):
    """A refinement name is a type name: one module, one definition."""

    def _two_inputs(self, second: str) -> str:
        return ("graph g {\n input a: i32 in 1..12 as Month\n"
                f" input b: {second} as Month\n out r = a\n}}\n")

    def test_same_definition_may_be_repeated(self):
        validate_module(parse_text(self._two_inputs("i32 in 1..12")))

    def test_conflicting_bounds_are_rejected(self):
        with self.assertRaisesRegex(NovaError, "Month"):
            validate_module(parse_text(self._two_inputs("i32 in 1..31")))

    def test_conflicting_base_is_rejected(self):
        with self.assertRaisesRegex(NovaError, "Month"):
            validate_module(parse_text(self._two_inputs("i64 in 1..12")))

    def test_conflict_across_graphs_is_rejected(self):
        source = ("graph a {\n input x: i32 in 1..12 as Month\n out r = x\n}\n"
                  "graph b {\n input x: i32 in 1..31 as Month\n out r = x\n}\n")
        with self.assertRaisesRegex(NovaError, "Month"):
            validate_module(parse_text(source))

    def test_null_refinement_is_rejected_not_ignored(self):
        module = parse_text("graph g {\n input a: i32\n out r = a\n}\n")
        module["graphs"][0]["nodes"][0]["attributes"] = {"refinement": None}
        with self.assertRaisesRegex(NovaError, "refinement"):
            validate_module(module)


if __name__ == "__main__":
    unittest.main()
