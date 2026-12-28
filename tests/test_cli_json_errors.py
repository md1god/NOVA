import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from nova.errors import ERROR_HINTS, ErrorCode, hint_for_code  # noqa: E402


class CliJsonErrorTests(unittest.TestCase):
    def test_every_c6_error_code_has_a_short_hint(self):
        codes = [v for k, v in vars(ErrorCode).items() if k.isupper() and isinstance(v, str)]
        self.assertTrue(codes)
        for code in codes:
            hint = hint_for_code(code)
            self.assertIsInstance(hint, str)
            self.assertTrue(hint.strip(), code)
            self.assertLessEqual(len(hint), 160, code)
            self.assertIn(code, ERROR_HINTS)

    def test_cli_json_error_output_uses_c6_code_and_hint(self):
        proc = subprocess.run(
            [sys.executable, "-m", "nova.cli", "nope.json", "--json"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        payload = json.loads(proc.stderr)
        self.assertEqual(payload["code"], ErrorCode.VALIDATION_ERROR)
        self.assertEqual(payload["category"], "validation")
        self.assertIn("Module file not found", payload["message"])
        self.assertEqual(payload["hint"], hint_for_code(payload["code"]))
        self.assertIsInstance(payload["payload"], dict)

    def test_cli_json_error_for_bad_input_value(self):
        # minimal valid module with i32 input
        mod = ROOT / "tests" / "fixtures" / "cli_json_bad_input.json"
        mod.write_text(json.dumps({
            "format": "nova.graph/0.1", "module": "m",
            "graphs": [{"name": "main",
                        "nodes": [{"id": "x", "op": "core.input", "version": 1, "inputs": {},
                                   "outputs": {"value": "i32"}, "attributes": {"name": "x"}}],
                        "outputs": {"x": "x.value"}}]
        }), encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "nova.cli", str(mod), "--input", "x=not-an-int", "--json"],
                cwd=ROOT, capture_output=True, text=True,
            )
        finally:
            mod.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stderr)
        self.assertEqual(payload["code"], ErrorCode.VALIDATION_ERROR)
        self.assertTrue(payload["hint"])

    def test_cli_non_json_error_preserves_human_format(self):
        proc = subprocess.run(
            [sys.executable, "-m", "nova.cli", "nope.json"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("NOVA error:", proc.stderr)
        # should not be JSON
        with self.assertRaises(Exception):
            json.loads(proc.stderr)

    def test_novaerror_repr_includes_code_category_message(self):
        from nova.errors import NovaError, ErrorCategory, ErrorCode
        err = NovaError("boom", code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION)
        r = repr(err)
        self.assertIn("code='nova.execution.overflow'", r)
        self.assertIn("category='execution'", r)
        self.assertIn("message='boom'", r)
