import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from nova import conformance
from nova.conformance import load_cases, run_case

ROOT = Path(__file__).resolve().parent.parent / "conformance"
CASES = load_cases(ROOT)


class ConformanceFixtureInputLimitTests(unittest.TestCase):
    def test_valid_expected_sidecar_is_bounded_before_json_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            source = root / "valid" / "case.nova"
            source.write_text("graph main {\n}\n", encoding="utf-8")
            source.with_suffix(".expected.json").write_bytes(b" " * 17)
            with patch("nova.conformance.MAX_FIXTURE_FILE_BYTES", 16):
                with self.assertRaisesRegex(ValueError, "fixture file exceeds 16 bytes"):
                    load_cases(root)

    def test_cli_normalizes_invalid_directory_path_probe(self):
        output = io.StringIO()
        with patch("nova.conformance.Path.is_dir", side_effect=ValueError("embedded null byte")):
            with redirect_stdout(output):
                status = conformance.main(["bad\x00path"])
        self.assertEqual(status, 2)
        self.assertIn("Cannot inspect fixture directory", output.getvalue())
        self.assertNotIn("Traceback", output.getvalue())

    def test_cli_validates_fixtures_before_reporting_unavailable_wasm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "valid" / "missing-sidecar.nova").write_text(
                "graph g {}\\n", encoding="utf-8"
            )
            output = io.StringIO()
            with patch("nova.wasm.node_path", return_value=None):
                with redirect_stdout(output):
                    status = conformance.main(["--backend", "wasm", str(root)])
            self.assertEqual(status, 2)
            self.assertIn("Cannot load fixtures", output.getvalue())
            self.assertIn("missing missing-sidecar.expected.json", output.getvalue())
            self.assertNotIn("needs Node.js", output.getvalue())

    def test_invalid_fixture_source_is_bounded_before_text_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "invalid" / "case.nova").write_bytes(b"x" * 17)
            with patch("nova.conformance.MAX_FIXTURE_FILE_BYTES", 16):
                with self.assertRaisesRegex(ValueError, "fixture file exceeds 16 bytes"):
                    load_cases(root)

    def test_cli_reports_json_token_limit_as_controlled_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "valid" / "case.nova").write_text("graph g {}\n", encoding="utf-8")
            (root / "valid" / "case.expected.json").write_text(
                '{"result":{}}', encoding="utf-8"
            )
            output = io.StringIO()
            with patch("nova.json_limits.MAX_JSON_TOKENS", 2):
                with redirect_stdout(output):
                    status = conformance.main([str(root)])
            self.assertEqual(status, 2)
            self.assertIn("Cannot load fixtures", output.getvalue())
            self.assertIn("token", output.getvalue().lower())
            self.assertNotIn("Traceback", output.getvalue())


class ConformanceSuite(unittest.TestCase):
    def test_suite_is_not_empty_and_covers_both_kinds(self):
        kinds = {case.kind for case in CASES}
        self.assertEqual(kinds, {"valid", "invalid"})
        self.assertGreaterEqual(len(CASES), 40)

    def test_cli_reports_recursion_error_from_deep_fixture_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid").mkdir()
            (root / "invalid").mkdir()
            (root / "valid" / "deep.nova").write_text("graph g {}\n", encoding="utf-8")
            nested = "[" * 2000 + "0" + "]" * 2000
            (root / "valid" / "deep.expected.json").write_text(
                '{"result": ' + nested + "}", encoding="utf-8"
            )
            output = io.StringIO()
            with redirect_stdout(output):
                status = conformance.main([str(root)])
            self.assertEqual(status, 2)
            self.assertIn("Cannot load fixtures", output.getvalue())
            self.assertNotIn("Traceback", output.getvalue())

    def test_runner_detects_nonconformance(self):
        from nova.conformance import Case
        from nova.core import execute_module

        good = next(c for c in CASES if c.name == "arith-add-sub-mul")
        run_case(good)
        wrong = Case(good.name, "valid", good.path, {"result": {"product": 0}})
        with self.assertRaises(AssertionError):
            run_case(wrong)
        # A backend that never rejects anything fails the invalid cases.
        lenient = lambda module, graph, caps, inputs=None: {}
        bad = next(c for c in CASES if c.name == "dependency-cycle")
        with self.assertRaises(AssertionError):
            run_case(bad, lenient)
        run_case(bad, execute_module)


def _make(case):
    def test(self):
        run_case(case)
    return test


for _case in CASES:
    setattr(ConformanceSuite, "test_" + _case.kind + "_" + _case.name.replace("-", "_"), _make(_case))


if __name__ == "__main__":
    unittest.main()
