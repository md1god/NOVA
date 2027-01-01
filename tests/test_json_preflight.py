"""The shared JSON token budget must run before every large JSON parser."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from nova.core import load_module
from nova import cli as nova_cli
from nova.errors import NovaError
from nova.experiment import parse_json as parse_experiment_json
from nova.json_limits import MAX_JSON_TOKENS
from nova.receipt import main as receipt_main


def over_budget_json() -> str:
    values = ",".join("0" for _ in range(MAX_JSON_TOKENS + 1))
    return '{"data":[' + values + ']}'


class SharedJsonPreflightTests(unittest.TestCase):
    def test_core_module_parser_rejects_before_json_loads(self):
        payload = over_budget_json()
        with mock.patch("nova.core.json.loads",
                        side_effect=AssertionError("json.loads must not run")):
            with self.assertRaisesRegex(NovaError, "JSON token count"):
                load_module(payload)

    def test_receipt_cli_rejects_before_json_loads(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "oversized-receipt.json"
            path.write_text(over_budget_json(), "utf-8")
            stderr = io.StringIO()
            with mock.patch("nova.receipt.json.loads",
                            side_effect=AssertionError("json.loads must not run")):
                with redirect_stderr(stderr):
                    status = receipt_main(["verify", str(path)])
            self.assertEqual(status, 2)
            self.assertIn("JSON token count", stderr.getvalue())

    def test_receipt_cli_input_rejects_excessive_json_tokens(self):
        from nova.receipt import _parse_input
        with self.assertRaisesRegex(NovaError, "JSON token count"):
            _parse_input("value=" + over_budget_json())

    def test_main_cli_json_input_rejects_before_json_loads(self):
        stderr = io.StringIO()
        with mock.patch("nova.json_limits.MAX_JSON_TOKENS", 3):
            with mock.patch("sys.argv", [
                "nova", "examples/inputs.nova", "--input", "x=[1,2,3]"
            ]):
                with redirect_stderr(stderr):
                    status = nova_cli.main()
        self.assertEqual(status, 2)
        self.assertIn("JSON token count", stderr.getvalue())

    def test_experiment_parser_rejects_before_json_loads(self):
        payload = over_budget_json().encode("utf-8")
        with mock.patch("nova.experiment.json.loads",
                        side_effect=AssertionError("json.loads must not run")):
            with self.assertRaisesRegex(NovaError, "JSON token count"):
                parse_experiment_json(payload)

    def test_rejects_excessive_nesting_before_json_loads(self):
        from nova.json_limits import preflight_json_tokens

        payload = "[" * 5 + "0" + "]" * 5
        with mock.patch("nova.json_limits.MAX_JSON_DEPTH", 4):
            with self.assertRaisesRegex(NovaError, "nesting depth"):
                preflight_json_tokens(payload)

    def test_depth_decreases_after_closed_containers(self):
        from nova.json_limits import preflight_json_tokens

        with mock.patch("nova.json_limits.MAX_JSON_DEPTH", 2):
            preflight_json_tokens("[[0],[1]]")

    def test_rejects_oversized_single_string_before_json_loads(self):
        from nova.json_limits import preflight_json_tokens

        payload = '"' + ("x" * 20) + '"'
        with mock.patch("nova.json_limits.MAX_JSON_CHARS", 16):
            with self.assertRaisesRegex(NovaError, "text length"):
                preflight_json_tokens(payload)


if __name__ == "__main__":
    unittest.main()
