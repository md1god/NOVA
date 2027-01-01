import copy
import json
import unittest

import nova.receipt as receipt_module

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


class ReceiptModuleDocstringTests(unittest.TestCase):
    def test_docstring_has_no_unintended_control_characters(self):
        doc = receipt_module.__doc__ or ""
        self.assertFalse(any(ord(char) < 32 and char not in "\n\r" for char in doc))
        self.assertIn("`trustedBase`", doc)
        self.assertIn("`assumptions`", doc)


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

    def test_receipt_cli_rejects_oversized_file_before_json_parse(self):
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch
        from nova.receipt import main as receipt_main

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized.receipt.json"
            path.write_bytes(b" " * 18)
            stderr = StringIO()
            with patch.object(receipt_module, "MAX_RECEIPT_BYTES", 16):
                with redirect_stderr(stderr):
                    status = receipt_main(["verify", str(path)])
        self.assertEqual(status, 2)
        self.assertIn("Receipt file exceeds 16 bytes.", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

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



class StrictNestedReceiptSchemaTests(unittest.TestCase):
    V2_SOURCE = """module v2
graph main {
  input n: i32
  zero: i32 = const 0
  positive: bool = core.i32.gt(left: n, right: zero)
  ensure positive
  out n = n
}
"""

    def receipts(self):
        return (
            make_receipt(parse_text(SRC), inputs={"x": 40, "y": 2}),
            make_receipt(parse_text(self.V2_SOURCE), inputs={"n": 1}),
        )

    def test_module_must_be_an_embedded_object_not_json_text(self):
        for receipt in self.receipts():
            with self.subTest(format=receipt["format"]):
                bad = copy.deepcopy(receipt)
                bad["module"] = json.dumps(bad["module"], sort_keys=True)
                bad["digests"]["module"] = digest(bad["module"])
                self.assertIn("'module' must be an object.", verify_receipt(bad))

    def test_inputs_must_be_an_object_not_a_pair_array(self):
        for receipt in self.receipts():
            with self.subTest(format=receipt["format"]):
                bad = copy.deepcopy(receipt)
                bad["inputs"] = [[key, value] for key, value in receipt["inputs"].items()]
                bad["digests"]["inputs"] = digest(bad["inputs"])
                self.assertIn("'inputs' must be an object.", verify_receipt(bad))

    def test_graph_must_be_the_resolved_graph_name(self):
        for receipt in self.receipts():
            with self.subTest(format=receipt["format"]):
                bad = copy.deepcopy(receipt)
                bad["graph"] = None
                self.assertIn("'graph' must be a non-empty string.", verify_receipt(bad))

    def test_digest_keys_must_match_the_receipt_version_exactly(self):
        for receipt in self.receipts():
            with self.subTest(format=receipt["format"]):
                extra = copy.deepcopy(receipt)
                extra["digests"]["future"] = "0" * 64
                self.assertIn("Unknown digest field 'future'.", verify_receipt(extra))

                missing = copy.deepcopy(receipt)
                del missing["digests"]["inputs"]
                self.assertIn("Missing digest field 'inputs'.", verify_receipt(missing))


    def test_receipt_cli_rejects_duplicate_nested_json_keys(self):
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from nova.receipt import main as receipt_main

        receipt = self.receipts()[0]
        raw = json.dumps(receipt, separators=(",", ":"))
        token = '"inputs":{"x":40,"y":2}'
        self.assertIn(token, raw)
        raw = raw.replace(token, '"inputs":{"x":40,"x":40,"y":2}', 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate-nested.receipt.json"
            path.write_text(raw, encoding="utf-8")
            stderr = StringIO()
            with redirect_stderr(stderr):
                status = receipt_main(["verify", str(path)])
        self.assertEqual(status, 2)
        self.assertIn("Duplicate JSON object key 'x'.", stderr.getvalue())


TRACE_SOURCE = """module e
graph main {
  capability log: Trace.Write
  input x: i32
  t: i32 = core.i32.trace(value: x) using log
  out v = t
}
"""

TRACE_CONTRACT_SOURCE = """module ec
graph main {
  capability log: Trace.Write
  input x: i32
  t: i32 = core.i32.trace(value: x) using log
  zero: i32 = const 0
  positive: bool = core.i32.gt(left: t, right: zero)
  ensure positive
  out v = t
}
"""


class TrustedBaseReceiptTests(unittest.TestCase):
    def test_effectful_receipt_is_v03_with_metadata_and_assumption(self):
        receipt = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        self.assertEqual(receipt["format"], "nova.receipt/0.3")
        self.assertEqual(receipt["result"], {"v": 7})
        self.assertEqual(
            set(receipt["digests"]),
            {"module", "inputs", "result", "trustedBase", "assumptions"},
        )
        self.assertEqual(set(receipt["trustedBase"]), {"validator", "numericKernel", "runtime"})
        for identity in receipt["trustedBase"].values():
            self.assertEqual(set(identity), {"name", "version"})
            self.assertTrue(identity["name"].strip() and identity["version"].strip())
        self.assertEqual(len(receipt["assumptions"]), 1)
        step = receipt["assumptions"][0]
        self.assertEqual(step["node"], "t")
        self.assertEqual(step["op"], "core.i32.trace")
        self.assertEqual(step["effects"], ["trace.write"])
        self.assertIn("deterministic in-memory replay stubs", step["assumption"])
        self.assertEqual(verify_receipt(receipt), [])
        self.assertEqual(canonical(receipt["trustedBase"]), canonical(make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})["trustedBase"]))


    def test_legacy_v03_effect_assumption_remains_verifiable(self):
        receipt = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        legacy = copy.deepcopy(receipt)
        legacy["assumptions"][0]["assumption"] = (
            "host grants the declared capability and executes the effect; "
            "external effect output is outside this receipt"
        )
        legacy["digests"]["assumptions"] = digest(legacy["assumptions"])
        self.assertEqual(verify_receipt(legacy), [])

    def test_effectful_receipt_with_contracts(self):
        holding = make_receipt(parse_text(TRACE_CONTRACT_SOURCE), inputs={"x": 2})
        self.assertEqual(holding["format"], "nova.receipt/0.3")
        self.assertEqual(holding["contracts"]["outcome"], "holds")
        self.assertIn("contracts", holding["digests"])
        self.assertEqual(verify_receipt(holding), [])
        violated = make_receipt(parse_text(TRACE_CONTRACT_SOURCE), inputs={"x": -2})
        self.assertEqual(violated["contracts"]["outcome"], "violated")
        self.assertEqual(verify_receipt(violated), [])

    def test_tampered_assumptions_rejected_even_with_recomputed_digest(self):
        base = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        for mutate in (
            lambda r: r["assumptions"][0].update(node="other"),
            lambda r: r["assumptions"][0].update(op="core.f64.add"),
            lambda r: r["assumptions"][0].update(effects=["trace.write", "network"]),
            lambda r: r["assumptions"][0].update(assumption="trust me"),
            lambda r: r["assumptions"].append(dict(r["assumptions"][0], node="extra")),
            lambda r: r["assumptions"].clear(),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            bad["digests"]["assumptions"] = digest(bad["assumptions"])
            with self.subTest(assumptions=bad["assumptions"]):
                self.assertTrue(verify_receipt(bad))

    def test_tampered_trusted_base_rejected(self):
        base = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        bad = copy.deepcopy(base)
        bad["trustedBase"]["runtime"]["version"] = "tampered"
        self.assertIn("Digest mismatch for trustedBase.", verify_receipt(bad))
        bad["digests"]["trustedBase"] = digest(bad["trustedBase"])
        self.assertEqual(verify_receipt(bad), [])
        malformed = copy.deepcopy(base)
        malformed["trustedBase"]["runtime"] = "cpython"
        malformed["digests"]["trustedBase"] = digest(malformed["trustedBase"])
        self.assertTrue(any("trustedBase.runtime" in p for p in verify_receipt(malformed)))
        missing = copy.deepcopy(base)
        del missing["trustedBase"]
        self.assertEqual(verify_receipt(missing), ["Missing field 'trustedBase'."])

    def test_v01_and_v02_cannot_carry_v03_metadata(self):
        plain = make_receipt(parse_text(SRC), inputs={"x": 40, "y": 2})
        for field, value in (
            ("trustedBase", make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 1})["trustedBase"]),
            ("assumptions", []),
        ):
            bad = copy.deepcopy(plain)
            bad[field] = value
            with self.subTest(field=field):
                self.assertEqual(verify_receipt(bad), [f"Unknown receipt field {field!r}."])

    def test_v03_contract_presence_matches_graph_contracts(self):
        effect_receipt = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        with_contracts = copy.deepcopy(effect_receipt)
        with_contracts["contracts"] = {"ensures": [], "verdicts": {}, "outcome": "holds"}
        with_contracts["digests"]["contracts"] = digest(with_contracts["contracts"])
        self.assertIn(
            "A 0.3 receipt may carry contracts only for a graph with ensures.",
            verify_receipt(with_contracts),
        )
        contract_receipt = make_receipt(parse_text(TRACE_CONTRACT_SOURCE), inputs={"x": 2})
        without_contracts = copy.deepcopy(contract_receipt)
        del without_contracts["contracts"]
        del without_contracts["digests"]["contracts"]
        self.assertIn(
            "A 0.3 receipt for a graph with ensures must carry contracts.",
            verify_receipt(without_contracts),
        )

    def test_browser_verifier_agrees_on_v03_trace_receipts(self):
        try:
            from test_conformance_agreement import NODE, run_js
        except Exception:
            self.skipTest("browser test helper unavailable")
        if not NODE:
            self.skipTest("node is not installed")
        valid = make_receipt(parse_text(TRACE_SOURCE), inputs={"x": 7})
        contract = make_receipt(parse_text(TRACE_CONTRACT_SOURCE), inputs={"x": 2})
        legacy = copy.deepcopy(valid)
        legacy["assumptions"][0]["assumption"] = (
            "host grants the declared capability and executes the effect; "
            "external effect output is outside this receipt"
        )
        legacy["digests"]["assumptions"] = digest(legacy["assumptions"])
        tampered = copy.deepcopy(valid)
        tampered["assumptions"][0]["node"] = "other"
        tampered["digests"]["assumptions"] = digest(tampered["assumptions"])
        got = run_js({"valid": valid, "legacy": legacy, "contract": contract, "tampered": tampered})
        self.assertEqual(got["valid"]["status"], "verified")
        self.assertEqual(got["legacy"]["status"], "verified")
        self.assertEqual(got["contract"]["status"], "verified")
        self.assertEqual(got["contract"]["contracts"], "holds")
        self.assertEqual(got["tampered"]["status"], "failed")

class ReceiptSideEffectIsolationTests(unittest.TestCase):
    def test_effectful_receipts_do_not_open_network_or_database_resources(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        from nova import platform_apis

        network = parse_text("""
graph main {
  capability net: Network.Client
  input message: bytes
  echoed: bytes = core.net.tcp.echo(message: message) using net
  out value = echoed
}
""")
        database = parse_text("""
graph main {
  capability db: Database.ReadWrite
  path: str = const "receipt.db"
  key: str = const "k"
  value: str = const "v"
  got: str = core.db.sqlite.roundtrip(path: path, key: key, value: value) using db
  out value = got
}
""")
        with ExitStack() as stack:
            stack.enter_context(patch.object(
                platform_apis, "tcp_echo_roundtrip",
                side_effect=AssertionError("receipt replay opened a TCP socket"),
            ))
            stack.enter_context(patch.object(
                platform_apis, "db_put_get_fd",
                side_effect=AssertionError("receipt replay opened SQLite"),
            ))
            net_receipt = make_receipt(network, inputs={"message": [112, 105, 110, 103]})
            db_receipt = make_receipt(database)
            self.assertEqual(verify_receipt(net_receipt), [])
            self.assertEqual(verify_receipt(db_receipt), [])

    def test_receipt_verifier_uses_independent_effect_state_per_backend(self):
        from contextlib import ExitStack
        from unittest.mock import patch

        module = parse_text("""
graph main {
  capability db: Database.ReadWrite
  path: str = const "state.db"
  key: str = const "k"
  value: str = const "v"
  got: str = core.db.sqlite.roundtrip(path: path, key: key, value: value) using db
  out value = got
}
""")
        receipt = make_receipt(module)
        states = {}
        original_interpreter = receipt_module.execute_module
        original_python = receipt_module.execute_module_compiled

        def capture(label, original):
            def wrapped(program, graph, grants, inputs, *args, **kwargs):
                states[label] = grants["db"].receipt_state
                return original(program, graph, grants, inputs, *args, **kwargs)
            return wrapped

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                receipt_module, "execute_module",
                side_effect=capture("interpreter", original_interpreter),
            ))
            stack.enter_context(patch.object(
                receipt_module, "execute_module_compiled",
                side_effect=capture("python", original_python),
            ))
            self.assertEqual(verify_receipt(receipt), [])
        self.assertIn("interpreter", states)
        self.assertIn("python", states)
        self.assertIsNot(states["interpreter"], states["python"])

    def test_receipt_noop_grants_have_independent_state_per_receipt(self):
        from nova.receipt import _noop_grants
        module = parse_text("""
graph main {
  capability db: Database.ReadWrite
  path: str = const "state.db"
  key: str = const "k"
  value: str = const "v"
  got: str = core.db.sqlite.roundtrip(path: path, key: key, value: value) using db
  out value = got
}
""")
        first = _noop_grants(module, "main")["db"]
        second = _noop_grants(module, "main")["db"]
        self.assertIsNot(first.receipt_state, second.receipt_state)
        self.assertFalse(hasattr(receipt_module, "_RECEIPT_DB_SCOPE"))

    def test_receipt_cli_rejects_symlink_and_fifo(self):
        import os
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from nova.receipt import main as receipt_main

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            regular = root / "receipt.json"
            regular.write_text("{}", encoding="utf-8")
            link = root / "receipt-link.json"
            link.symlink_to(regular)
            stderr = StringIO()
            with redirect_stderr(stderr):
                status = receipt_main(["verify", str(link)])
            self.assertEqual(status, 2)
            self.assertTrue(stderr.getvalue())
            if hasattr(os, "mkfifo"):
                fifo = root / "receipt.fifo"
                os.mkfifo(fifo)
                stderr = StringIO()
                with redirect_stderr(stderr):
                    status = receipt_main(["verify", str(fifo)])
                self.assertEqual(status, 2)
                self.assertIn("regular file", stderr.getvalue())

    def test_signature_wrapper_rejects_unknown_fields_and_invalid_keys_safely(self):
        base = make_receipt(parse_text(SRC), inputs={"x": 1, "y": 2})
        signed = receipt_module.sign_receipt(base, key=b"secret", key_id="k1")
        unknown = dict(signed, extra="ignored?")
        self.assertTrue(receipt_module.verify_receipt_signature(unknown, key=b"secret"))
        self.assertTrue(receipt_module.verify_receipt_signature(signed, key=b""))
        malformed = dict(signed, receipt={"value": float("nan")})
        self.assertIn(
            "receipt is not canonically serialisable",
            receipt_module.verify_receipt_signature(malformed, key=b"secret"),
        )


if __name__ == "__main__":
    unittest.main()
