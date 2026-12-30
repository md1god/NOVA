import json
import unittest
from unittest.mock import patch

from nova import core, pybackend, wasm
from nova.core import Limits
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.ngram import (
    NORMALIZATION_ARABIC_1,
    NORMALIZATION_NONE,
    NGRAM_FREQUENCY_OP,
    RESULT_FORMAT,
    TOKEN_FREQUENCY_OP,
    TOKENIZER_VERSION,
    evaluate,
)


def frequency_module(op, values):
    if op == TOKEN_FREQUENCY_OP:
        signature = (
            ("text", "tokenizer", "normalization"),
            ("str", "str", "str"),
        )
    else:
        signature = (
            ("text", "n", "tokenizer", "normalization"),
            ("str", "i32", "str", "str"),
        )
    nodes = []
    inputs = {}
    for index, (name, value_type) in enumerate(zip(signature[0], signature[1])):
        node_id = f"arg{index}"
        nodes.append({
            "id": node_id, "op": "core.const", "version": 1,
            "inputs": {}, "outputs": {"value": value_type},
            "attributes": {"value": values[name]},
        })
        inputs[name] = f"{node_id}.value"
    nodes.append({
        "id": "frequency", "op": op, "version": 1,
        "inputs": inputs, "outputs": {"value": "str"}, "attributes": {},
    })
    return {
        "format": "nova.graph/0.1",
        "module": "text_frequency_test",
        "graphs": [{"name": "main", "nodes": nodes, "outputs": {"result": "frequency.value"}}],
    }


class TextFrequencyTests(unittest.TestCase):
    def test_token_frequency_uses_pinned_whitespace_and_codepoint_sort(self):
        module = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": "pear\u00a0apple\tpear\u2003Banana, kiwi",
            "tokenizer": TOKENIZER_VERSION,
            "normalization": NORMALIZATION_NONE,
        })
        result = core.execute_module(module)["result"]
        payload = json.loads(result)
        self.assertEqual(payload["format"], RESULT_FORMAT)
        self.assertEqual(payload["kind"], "token")
        self.assertEqual(payload["tokenizer"], TOKENIZER_VERSION)
        self.assertEqual(payload["normalization"], NORMALIZATION_NONE)
        self.assertEqual(
            payload["entries"],
            [
                {"token": "Banana,", "count": 1},
                {"token": "apple", "count": 1},
                {"token": "kiwi", "count": 1},
                {"token": "pear", "count": 2},
            ],
        )
        self.assertEqual(result, core.execute_module(module)["result"])

    def test_tokenizer_keeps_punctuation_and_uses_all_pinned_whitespace(self):
        raw = "a,b\u0009c\u000b\u0085d\u00a0e\u1680f\u2007g\u2028h\u2029i\u202fj\u205fk\u3000l"
        module = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": raw,
            "tokenizer": TOKENIZER_VERSION,
            "normalization": NORMALIZATION_NONE,
        })
        payload = json.loads(core.execute_module(module)["result"])
        self.assertEqual([entry["token"] for entry in payload["entries"]],
                         ["a,b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l"])
        self.assertEqual(evaluate(
            TOKEN_FREQUENCY_OP,
            ("Hi,world!", TOKENIZER_VERSION, NORMALIZATION_NONE),
            "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
        ), json.dumps({
            "format": RESULT_FORMAT, "kind": "token", "n": 1,
            "normalization": NORMALIZATION_NONE, "tokenizer": TOKENIZER_VERSION,
            "entries": [{"token": "Hi,world!", "count": 1}],
        }, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")))

    def test_whitespace_1_includes_pinned_ascii_file_separators(self):
        raw = "one" + chr(0x1C) + "two" + chr(0x1D) + "three" + chr(0x1E) + "four" + chr(0x1F) + "five"
        module = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": raw,
            "tokenizer": TOKENIZER_VERSION,
            "normalization": NORMALIZATION_NONE,
        })
        payload = json.loads(core.execute_module(module)["result"])
        self.assertEqual(
            [entry["token"] for entry in payload["entries"]],
            ["five", "four", "one", "three", "two"],
        )

    def test_arabic_normalization_is_explicit_not_implicit(self):
        raw = "\u0623\u064e\u0647\u0652\u0644\u064b\u0627 \u0627\u0647\u0644\u0627"
        none = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": raw, "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        arabic = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": raw, "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_ARABIC_1,
        })
        self.assertEqual(json.loads(core.execute_module(none)["result"])["entries"][0]["count"], 1)
        normalized = json.loads(core.execute_module(arabic)["result"])
        self.assertEqual(normalized["entries"], [{"token": "\u0627\u0647\u0644\u0627", "count": 2}])

    def test_ngram_frequency_counts_ordered_windows_deterministically(self):
        module = frequency_module(NGRAM_FREQUENCY_OP, {
            "text": "red blue red blue red",
            "n": 2, "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        result = core.execute_module(module)["result"]
        payload = json.loads(result)
        self.assertEqual(payload["kind"], "ngram")
        self.assertEqual(payload["n"], 2)
        self.assertEqual(payload["entries"], [
            {"tokens": ["blue", "red"], "count": 2},
            {"tokens": ["red", "blue"], "count": 2},
        ])
        self.assertEqual(result, pybackend.execute_module_compiled(module)["result"])

    def test_ngram_larger_than_token_count_returns_empty_entries(self):
        module = frequency_module(NGRAM_FREQUENCY_OP, {
            "text": "one two",
            "n": 3, "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        self.assertEqual(json.loads(core.execute_module(module)["result"])["entries"], [])

    def test_invalid_tokenizer_and_normalization_fail_closed(self):
        for values in (
            {"text": "a b", "tokenizer": "host-default", "normalization": "none"},
            {"text": "a b", "tokenizer": TOKENIZER_VERSION, "normalization": "arabic-2"},
        ):
            module = frequency_module(TOKEN_FREQUENCY_OP, values)
            with self.subTest(values=values), self.assertRaises(NovaError):
                core.execute_module(module)

    def test_ngram_requires_positive_plain_integer(self):
        with self.assertRaises(NovaError):
            evaluate(
                NGRAM_FREQUENCY_OP,
                ("a b", 0, TOKENIZER_VERSION, NORMALIZATION_NONE),
                "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
            )
        with self.assertRaises(NovaError):
            evaluate(
                NGRAM_FREQUENCY_OP,
                ("a b", True, TOKENIZER_VERSION, NORMALIZATION_NONE),
                "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
            )

    def test_token_count_and_utf8_byte_budgets_fail_closed(self):
        module = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": "one two three", "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        with self.assertRaises(NovaError) as caught:
            core.execute_module(module, limits=Limits(max_array_length=2))
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)
        with patch("nova.ngram.MAX_TEXT_BYTES", 2):
            with self.assertRaises(NovaError) as caught:
                core.execute_module(frequency_module(TOKEN_FREQUENCY_OP, {
                    "text": "one", "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
                }))
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)

    def test_input_byte_budget_is_checked_before_normalization(self):
        with patch("nova.ngram.MAX_TEXT_BYTES", 2):
            with patch("nova.ngram._normalize") as normalize:
                with self.assertRaises(NovaError) as caught:
                    evaluate(
                        TOKEN_FREQUENCY_OP,
                        ("abc", TOKENIZER_VERSION, NORMALIZATION_ARABIC_1),
                        "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
                    )
                normalize.assert_not_called()
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)
        normalize.assert_not_called()

    def test_ngram_rejects_values_outside_positive_i32_range(self):
        with self.assertRaises(NovaError):
            evaluate(
                NGRAM_FREQUENCY_OP,
                ("one two", 2**31, TOKENIZER_VERSION, NORMALIZATION_NONE),
                "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
            )

    def test_frequency_result_byte_budget_reports_its_own_resource_kind(self):
        module = frequency_module(TOKEN_FREQUENCY_OP, {
            "text": "one", "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        with patch("nova.ngram.MAX_FREQUENCY_RESULT_BYTES", 10):
            with self.assertRaises(NovaError) as caught:
                core.execute_module(module)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)
        self.assertEqual(caught.exception.payload["kind"], "result_bytes")

    def test_ngram_work_budget_fails_before_window_enumeration(self):
        module = frequency_module(NGRAM_FREQUENCY_OP, {
            "text": "one two three four",
            "n": 2, "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        with patch("nova.ngram.MAX_TEXT_FREQUENCY_WORK", 1):
            with self.assertRaises(NovaError) as caught:
                core.execute_module(module)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)

    def test_reference_and_compiled_python_match_and_wasm_rejects(self):
        module = frequency_module(NGRAM_FREQUENCY_OP, {
            "text": "a b a b", "n": 2,
            "tokenizer": TOKENIZER_VERSION, "normalization": NORMALIZATION_NONE,
        })
        expected = core.execute_module(module)
        self.assertEqual(pybackend.execute_module_compiled(module), expected)
        with self.assertRaises(NovaError):
            wasm.compile_graph(module)

    def test_invalid_unicode_scalar_is_rejected(self):
        with self.assertRaises(NovaError):
            evaluate(
                TOKEN_FREQUENCY_OP,
                ("\ud800", TOKENIZER_VERSION, NORMALIZATION_NONE),
                "direct", max_array_length=10, normalize_arabic=core.normalize_arabic,
            )


if __name__ == "__main__":
    unittest.main()
