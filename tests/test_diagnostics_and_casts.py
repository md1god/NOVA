import unittest

from nova.errors import ErrorCategory, ErrorCode, NovaError, diagnostic_for, hint_for_code
from nova.int64 import evaluate as i64_eval
from nova.uint64 import evaluate as u64_eval


class DiagnosticsAndCastsTests(unittest.TestCase):
    def test_i64_to_i32_cast_overflow_is_typed_and_stable(self):
        with self.assertRaises(NovaError) as ctx:
            i64_eval("core.i64.to_i32.checked", [2**40], "node:cast")
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.OVERFLOW)
        self.assertEqual(err.category, ErrorCategory.EXECUTION)
        self.assertEqual(err.payload["op"], "core.i64.to_i32.checked")
        self.assertEqual(err.payload["where"], "node:cast")
        self.assertEqual(err.payload["from_type"], "i64")
        self.assertEqual(err.payload["to_type"], "i32")
        self.assertEqual(err.payload["value"], 2**40)
        d = diagnostic_for(err)
        self.assertEqual(d["code"], ErrorCode.OVERFLOW)
        self.assertEqual(d["category"], ErrorCategory.EXECUTION)
        self.assertEqual(d["hint"], hint_for_code(ErrorCode.OVERFLOW))

    def test_u64_to_i64_cast_overflow_is_typed(self):
        with self.assertRaises(NovaError) as ctx:
            u64_eval("core.u64.to_i64.checked", [2**63], "n")
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.OVERFLOW)
        self.assertEqual(err.payload["from_type"], "u64")
        self.assertEqual(err.payload["to_type"], "i64")

    def test_i64_to_u64_negative_cast_is_typed(self):
        with self.assertRaises(NovaError) as ctx:
            u64_eval("core.i64.to_u64.checked", [-1], "n")
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.OVERFLOW)
        self.assertEqual(err.payload["from_type"], "i64")
        self.assertEqual(err.payload["to_type"], "u64")

    def test_divide_by_zero_has_stable_diagnostic(self):
        with self.assertRaises(NovaError) as ctx:
            i64_eval("core.i64.div.checked", [1, 0], "n")
        err = ctx.exception
        self.assertEqual(err.code, ErrorCode.DIVIDE_BY_ZERO)
        self.assertEqual(err.category, ErrorCategory.EXECUTION)
        d = err.to_dict()
        self.assertEqual(d["code"], ErrorCode.DIVIDE_BY_ZERO)
        self.assertEqual(d["category"], ErrorCategory.EXECUTION)
        self.assertIn("message", d)
        diag = diagnostic_for(err)
        self.assertTrue(diag["hint"])

    def test_widening_cast_is_explicit_and_exact(self):
        self.assertEqual(i64_eval("core.i32.to_i64", [-(2**31)], "n"), -(2**31))
        self.assertEqual(i64_eval("core.i32.to_i64", [2**31 - 1], "n"), 2**31 - 1)

    def test_text_parse_error_is_typed_validation_diagnostic(self):
        # text.py parsing failures surface as typed NovaError validation diagnostics.
        from nova.text import parse_text
        with self.assertRaises(NovaError) as ctx:
            parse_text('graph main {\n  x: i32 = add(1 2)\n  out x = x\n}\n')
        err = ctx.exception
        self.assertEqual(err.category, ErrorCategory.VALIDATION)
        diag = diagnostic_for(err)
        self.assertEqual(diag["category"], ErrorCategory.VALIDATION)
        self.assertTrue(diag["message"])
        self.assertTrue(diag["hint"]) 


if __name__ == "__main__":
    unittest.main()
