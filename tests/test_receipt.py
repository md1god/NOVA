import copy
import json
import unittest

from nova.core import NovaError
from nova.receipt import canonical, digest, make_receipt, verify_receipt
from nova.text import parse_text

SRC = """module m
graph main {
  input x: i32
  input y: i32
  s: i32 = core.i32.add.checked(left: x, right: y)
  out sum = s
}
"""


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.module = parse_text(SRC)
        self.receipt = make_receipt(self.module, inputs={"x": 40, "y": 2})

    def test_roundtrip_verifies(self):
        self.assertEqual(self.receipt["result"], {"sum": 42})
        self.assertEqual(verify_receipt(self.receipt), [])

    def test_deterministic_digests(self):
        again = make_receipt(self.module, inputs={"y": 2, "x": 40})
        self.assertEqual(self.receipt["digests"], again["digests"])

    def test_tampered_result_rejected(self):
        bad = copy.deepcopy(self.receipt)
        bad["result"]["sum"] = 43
        self.assertTrue(verify_receipt(bad))

    def test_tampered_result_with_fixed_digest_still_rejected(self):
        from nova.receipt import digest
        bad = copy.deepcopy(self.receipt)
        bad["result"]["sum"] = 43
        bad["digests"]["result"] = digest(bad["result"])
        self.assertTrue(any("reproduce" in p for p in verify_receipt(bad)))

    def test_tampered_input_rejected(self):
        bad = copy.deepcopy(self.receipt)
        bad["inputs"]["x"] = 41
        self.assertTrue(verify_receipt(bad))

    def test_garbage_receipts_do_not_crash(self):
        for junk in (None, 5, [], {}, {"format": "nova.receipt/0.1"},
                     {**self.receipt, "digests": 3}, {**self.receipt, "module": 7}):
            self.assertTrue(verify_receipt(junk))

    def test_backends_declaration_is_required_and_exact_for_both_formats(self):
        v2_source = """module c
graph main {
  input n: i32
  zero: i32 = const 0
  ok: bool = core.i32.gt(left: n, right: zero)
  ensure ok
  out n = n
}
"""
        receipts = (
            self.receipt,
            make_receipt(parse_text(v2_source), inputs={"n": 1}),
        )
        invalid_declarations = (
            [], ["interpreter"], ["python", "interpreter"],
            ["interpreter", "python", "wasm"], "interpreter,python", None,
        )
        for receipt in receipts:
            with self.subTest(format=receipt["format"]):
                missing = copy.deepcopy(receipt)
                del missing["backends"]
                self.assertEqual(verify_receipt(missing), ["Missing field 'backends'."])
                for invalid in invalid_declarations:
                    with self.subTest(backends=invalid):
                        bad = copy.deepcopy(receipt)
                        bad["backends"] = invalid
                        self.assertEqual(
                            verify_receipt(bad),
                            ["'backends' must be exactly ['interpreter', 'python']."],
                        )

    def test_make_receipt_rejects_malformed_graph_containers_with_nova_error(self):
        malformed = (
            {},
            {"format": "nova.graph/0.1", "graphs": []},
            {"format": "nova.graph/0.1", "graphs": {}},
            {"format": "nova.graph/0.1", "graphs": [None]},
            {"format": "nova.graph/0.1", "graphs": [{"nodes": [], "outputs": {}}]},
            {"format": "nova.graph/0.1", "graphs": [{"name": "main", "nodes": [], "outputs": {}, "ensures": 7}]},
        )
        for module in malformed:
            with self.subTest(module=module):
                with self.assertRaises(NovaError):
                    make_receipt(module)

    def test_verify_receipt_reports_malformed_graph_collections_without_crashing(self):
        malformed = (
            {"format": "nova.graph/0.1"},
            {"format": "nova.graph/0.1", "graphs": []},
            {"format": "nova.graph/0.1", "graphs": {}},
            {"format": "nova.graph/0.1", "graphs": [None]},
            {"format": "nova.graph/0.1", "graphs": [{}]},
        )
        for module in malformed:
            with self.subTest(module=module):
                bad = copy.deepcopy(self.receipt)
                bad["module"] = module
                bad["digests"]["module"] = digest(module)
                problems = verify_receipt(bad)
                self.assertTrue(problems)
                self.assertTrue(all(isinstance(problem, str) for problem in problems))

    def test_overflow_input_fails_closed(self):
        with self.assertRaises(NovaError):
            make_receipt(self.module, inputs={"x": 2**31 - 1, "y": 1})

    def test_receipt_cli_rejects_duplicate_json_keys(self):
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from nova.receipt import main as receipt_main

        raw = json.dumps(self.receipt, separators=(",", ":"))
        token = '"format":"nova.receipt/0.1"'
        self.assertIn(token, raw)
        raw = raw.replace(token, token + ',"format":"nova.receipt/0.1"', 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.receipt.json"
            path.write_text(raw, encoding="utf-8")
            stderr = StringIO()
            with redirect_stderr(stderr):
                status = receipt_main(["verify", str(path)])
        self.assertEqual(status, 2)
        self.assertIn("Duplicate JSON object key 'format'.", stderr.getvalue())

    def test_receipt_make_rejects_duplicate_input_names(self):
        import tempfile
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from pathlib import Path
        from nova.receipt import main as receipt_main

        with tempfile.TemporaryDirectory() as directory:
            module_path = Path(directory) / "inputs.nova"
            module_path.write_text(SRC, encoding="utf-8")
            stderr, stdout = StringIO(), StringIO()
            with redirect_stderr(stderr), redirect_stdout(stdout):
                status = receipt_main(["make", str(module_path), "--input", "x=40", "--input", "x=41"])
        self.assertEqual(status, 2)
        self.assertIn("Duplicate --input 'x'.", stderr.getvalue())
        self.assertEqual(stdout.getvalue(), "")

    def test_canonical_rejects_nan(self):
        with self.assertRaises(NovaError):
            canonical({"a": float("nan")})


if __name__ == "__main__":
    unittest.main()


class UnknownTopLevelFieldTests(unittest.TestCase):
    def test_unknown_top_level_field_rejected(self):
        module = parse_text(SRC)
        receipt = make_receipt(module, inputs={"x": 40, "y": 2})
        bad = copy.deepcopy(receipt)
        bad["future_meta"] = {"note": "hello"}
        self.assertEqual(verify_receipt(bad), ["Unknown receipt field 'future_meta'."])

    def test_v01_and_v02_receipts_still_verify(self):
        module = parse_text(SRC)
        v1 = make_receipt(module, inputs={"x": 40, "y": 2})
        self.assertEqual(v1["format"], "nova.receipt/0.1")
        self.assertEqual(verify_receipt(v1), [])
        v2_src = """module c
graph main {
  input n: i32
  zero: i32 = const 0
  ok: bool = core.i32.gt(left: n, right: zero)
  require ok
  ensure ok
  out n = n
}
"""
        v2 = make_receipt(parse_text(v2_src), inputs={"n": 1})
        self.assertEqual(v2["format"], "nova.receipt/0.2")
        self.assertEqual(verify_receipt(v2), [])

    def test_all_saved_repository_receipts_verify(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        paths = sorted(root.glob("examples/**/**/*.receipt.json"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            receipt = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(verify_receipt(receipt), [], path.as_posix())

    def test_v01_receipt_with_contracts_rejected(self):
        module = parse_text(SRC)
        receipt = make_receipt(module, inputs={"x": 40, "y": 2})
        bad = copy.deepcopy(receipt)
        bad["contracts"] = {"outcome": "holds", "ensures": {}}
        self.assertEqual(verify_receipt(bad), ["A 0.1 receipt cannot carry contract verdicts."])

    def test_two_unknown_fields_rejected_with_sorted_messages(self):
        module = parse_text(SRC)
        receipt = make_receipt(module, inputs={"x": 40, "y": 2})
        bad = copy.deepcopy(receipt)
        bad["zeta"] = 1
        bad["alpha"] = 2
        self.assertEqual(
            verify_receipt(bad),
            ["Unknown receipt field 'alpha'.", "Unknown receipt field 'zeta'."],
        )

