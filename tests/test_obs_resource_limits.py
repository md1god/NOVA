"""Resource limits for untrusted NOVA observation archives."""
from __future__ import annotations

import unittest
from unittest import mock

from nova.errors import NovaError
from nova.obs import (
    MAX_JSON_TOKENS,
    _depth,
    _preflight_json_tokens,
    read_archive,
)


class ObservationArchiveResourceTests(unittest.TestCase):
    def test_token_budget_rejects_wide_arrays_before_json_decode(self):
        values = ",".join("0" for _ in range(MAX_JSON_TOKENS + 1))
        payload = ('{"observations":[' + values + ']}').encode("utf-8")
        with mock.patch("nova.obs.json.loads", side_effect=AssertionError("decoder was called")):
            with self.assertRaisesRegex(NovaError, "JSON token count"):
                read_archive(payload)

    def test_delimiters_inside_strings_do_not_consume_token_budget(self):
        text = '{"description":"' + ("[]{}:, " * 20_000) + '"}'
        _preflight_json_tokens(text)
        import json
        escaped = json.dumps({"description": ('quote " slash \\ symbols []{}:, ' * 500)})
        _preflight_json_tokens(escaped)

    def test_non_bytes_input_is_a_nova_error(self):
        for value in ("{}", bytearray(b"{}"), memoryview(b"{}")):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaisesRegex(NovaError, "must be bytes"):
                    read_archive(value)

    def test_depth_walk_handles_wide_shallow_arrays(self):
        _depth([0] * 100_000, "wide observation array")


if __name__ == "__main__":
    unittest.main()
