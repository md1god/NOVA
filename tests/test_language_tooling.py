import io
import json
import unittest
from unittest.mock import patch

from nova import linter as linter_module
from nova.core import execute_module, NovaError
from nova.formatter import format_text
from nova.linter import documentation_comments, lint_text
from nova import lsp as lsp_module
from nova.lsp import process_message, read_message, write_message
from nova.text import parse_text


SOURCE = """module demo
graph main {
value: i32 = const 40
two: i32 = const 2
answer: i32 = core.i32.add.checked(left: value, right: two)
out answer = answer
}
"""

DOC_SOURCE = (
    "## Module overview.\n"
    "## Second line.\n"
    "module docs\n"
    "graph main {\n"
    "  ## Adds one.\n"
    "  value: i32 = const 1  ## trailing docs stay on their line\n"
    "  out answer = value\n"
    "}\n"
    "## unattached at end\n"
)


class NovaLanguageToolingTests(unittest.TestCase):
    def test_formatter_is_canonical_idempotent_and_semantics_preserving(self):
        formatted = format_text(SOURCE)
        self.assertEqual(formatted, (
            "module demo\n"
            "graph main {\n"
            "  value: i32 = const 40\n"
            "  two: i32 = const 2\n"
            "  answer: i32 = core.i32.add.checked(left: value, right: two)\n"
            "  out answer = answer\n"
            "}\n"
        ))
        self.assertEqual(format_text(formatted), formatted)
        self.assertEqual(execute_module(parse_text(SOURCE)), execute_module(parse_text(formatted)))

    def test_formatter_preserves_comments_on_graph_and_statements(self):
        source = (
            "module comments\n"
            "graph main { # graph comment\n"
            "value: i32 = const 1  # node comment\n"
            "out answer = value # output comment\n"
            "} # close comment\n"
        )
        formatted = format_text(source)
        self.assertIn("graph main {  # graph comment", formatted)
        self.assertIn("  value: i32 = const 1  # node comment", formatted)
        self.assertIn("  out answer = value  # output comment", formatted)
        self.assertIn("}  # close comment", formatted)
        self.assertEqual(format_text(formatted), formatted)

    def test_formatter_rejects_semantically_invalid_graph(self):
        invalid = "graph main {\n  bad: bool = const 7\n  out value = bad\n}\n"
        with self.assertRaises(NovaError):
            format_text(invalid)

    def test_linter_reports_validation_errors_and_style_warnings(self):
        diagnostics = lint_text("graph main {\n\tvalue: i32 = const 1  \n  out value = value\n}\n")
        self.assertEqual([item.code for item in diagnostics], [
            "nova.trailing-whitespace", "nova.tabs",
        ])
        broken = lint_text("graph main {\n  value: i32 = const nope\n}\n")
        self.assertEqual(len(broken), 1)
        self.assertEqual(broken[0].severity, "error")
        self.assertEqual(broken[0].line, 2)

    def test_linter_caps_style_diagnostic_fanout_and_reports_truncation(self):
        source = (
            "module bounded\n"
            "graph main {\n"
            + "\t \n" * 8
            + "value: i32 = const 1\n"
            + "out value = value\n"
            + "}\n"
        )
        with patch.object(linter_module, "MAX_DIAGNOSTICS", 4):
            diagnostics = lint_text(source)
        self.assertEqual(len(diagnostics), 4)
        self.assertEqual(
            [item.code for item in diagnostics],
            [
                "nova.trailing-whitespace",
                "nova.tabs",
                "nova.trailing-whitespace",
                "nova.diagnosticsTruncated",
            ],
        )
        self.assertIn("4-diagnostic limit", diagnostics[-1].message)

    def test_documentation_comments_extract_targets_and_ignore_plain_comments(self):
        docs = documentation_comments(DOC_SOURCE)
        self.assertEqual([(item.line, item.kind, item.target) for item in docs], [
            (1, "module", "docs"),
            (5, "statement", None),
            (9, "unattached", None),
        ])
        self.assertEqual(docs[0].text, "Module overview.\nSecond line.")
        self.assertEqual(docs[1].text, "Adds one.")
        self.assertEqual(docs[2].text, "unattached at end")
        self.assertEqual(documentation_comments("# only a plain comment\n"), [])

    def test_documentation_comments_target_module_and_graph_with_trailing_comments(self):
        source = (
            "## module docs\n"
            "module m # module comment\n"
            "## graph docs\n"
            "graph main {  # graph comment\n"
            "  value: i32 = const 1\n"
            "  out value = value\n"
            "}\n"
        )
        docs = documentation_comments(source)
        self.assertEqual([(item.line, item.kind, item.target) for item in docs], [
            (1, "module", "m"),
            (3, "graph", "main"),
        ])
        self.assertEqual(lint_text(source), [])

    def test_linter_reports_empty_and_unattached_documentation_comments(self):
        source = (
            "module m\n"
            "##\n"
            "graph main {\n"
            "  value: i32 = const 1\n"
            "  out value = value\n"
            "}\n"
            "## dangling\n"
        )
        diagnostics = lint_text(source)
        self.assertEqual(
            [(item.line, item.code, item.severity) for item in diagnostics],
            [
                (2, "nova.emptyDocComment", "warning"),
                (7, "nova.unattachedDocComment", "warning"),
            ],
        )

    def test_formatter_normalizes_documentation_comments_idempotently(self):
        source = (
            "module m\n"
            "##no-space\n"
            "# plain\n"
            "graph main {\n"
            "value: i32 = const 1  ##trailing\n"
            "out value = value\n"
            "}\n"
        )
        formatted = format_text(source)
        self.assertIn("## no-space\n", formatted)
        self.assertIn("# plain\n", formatted)
        self.assertIn("value: i32 = const 1  ## trailing\n", formatted)
        self.assertEqual(format_text(formatted), formatted)
        self.assertEqual(execute_module(parse_text(source)), execute_module(parse_text(formatted)))

    def test_documentation_comment_limits_fail_closed(self):
        source = (
            "## one\n# sep\n"
            "## two\n# sep\n"
            "## three\n"
            "module m\n"
            "graph main {\n"
            "  value: i32 = const 1\n"
            "  out value = value\n"
            "}\n"
        )
        with patch.object(linter_module, "MAX_DOC_BLOCKS", 2):
            with self.assertRaises(NovaError):
                documentation_comments(source)
            diagnostics = lint_text(source)
        self.assertEqual([item.code for item in diagnostics], ["nova.documentation"])
        self.assertEqual(diagnostics[0].severity, "error")
        with patch.object(linter_module, "MAX_DOC_TEXT_BYTES", 4):
            with self.assertRaises(NovaError):
                documentation_comments("## 12345\nmodule m\ngraph main {\n}\n")
        with patch.object(linter_module, "MAX_DOC_LINES", 1):
            with self.assertRaises(NovaError):
                documentation_comments("## a\n## b\nmodule m\ngraph main {\n}\n")

    def test_lsp_publishes_documentation_comment_diagnostics(self):
        documents = {}
        text = "module m\n##\ngraph main {\n  value: i32 = const 1\n  out value = value\n}\n"
        opened, _ = process_message({
            "jsonrpc": "2.0", "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": "file:///doc.nova", "text": text}},
        }, documents)
        diagnostics = opened[0]["params"]["diagnostics"]
        self.assertEqual([item["code"] for item in diagnostics], ["nova.emptyDocComment"])
        self.assertEqual(diagnostics[0]["severity"], 2)
        self.assertEqual(diagnostics[0]["range"]["start"]["line"], 1)

    def test_lsp_initialize_and_document_diagnostics(self):
        documents = {}
        init, stop = process_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, documents)
        self.assertFalse(stop)
        self.assertEqual(init[0]["result"]["capabilities"]["textDocumentSync"]["change"], 1)
        uri = "file:///workspace/main.nova"
        opened, stop = process_message({
            "jsonrpc": "2.0", "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": uri, "text": SOURCE}},
        }, documents)
        self.assertFalse(stop)
        self.assertEqual(documents[uri], SOURCE)
        self.assertEqual(opened[0]["params"]["diagnostics"], [])
        changed, _ = process_message({
            "jsonrpc": "2.0", "method": "textDocument/didChange",
            "params": {
                "textDocument": {"uri": uri},
                "contentChanges": [{"text": "graph main {\n  bad: bool = const 1\n}\n"}],
            },
        }, documents)
        # Core semantic errors do not yet carry source spans; the LSP reports the
        # first line as the fallback position rather than inventing a line map.
        self.assertEqual(changed[0]["params"]["diagnostics"][0]["range"]["start"]["line"], 0)
        self.assertEqual(changed[0]["params"]["diagnostics"][0]["severity"], 1)
        closed, _ = process_message({
            "jsonrpc": "2.0", "method": "textDocument/didClose",
            "params": {"textDocument": {"uri": uri}},
        }, documents)
        self.assertNotIn(uri, documents)
        self.assertEqual(closed[0]["params"]["diagnostics"], [])

    def test_lsp_content_length_framing_round_trips_utf8(self):
        message = {"jsonrpc": "2.0", "id": 9, "method": "initialize", "params": {"locale": "العربية"}}
        stream = io.BytesIO()
        write_message(stream, message)
        stream.seek(0)
        self.assertEqual(read_message(stream), message)

    def test_lsp_rejects_duplicate_headers_and_duplicate_json_members(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            read_message(io.BytesIO(
                b"Content-Length: 2\r\ncontent-length: 2\r\n\r\n{}"
            ))
        raw = b'{"jsonrpc":"2.0","jsonrpc":"1.0","method":"exit"}'
        frame = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw
        with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
            read_message(io.BytesIO(frame))

    def test_lsp_bounds_headers_and_rejects_nonstandard_json_numbers(self):
        with patch.object(lsp_module, "MAX_HEADER_BYTES", 32):
            with self.assertRaisesRegex(ValueError, "headers exceed"):
                read_message(io.BytesIO(b"X-Large: " + b"x" * 40 + b"\r\n\r\n"))
        raw = b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"x":NaN}}'
        frame = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw
        with self.assertRaisesRegex(ValueError, "non-standard JSON"):
            read_message(io.BytesIO(frame))

    def test_lsp_bounds_aggregate_open_document_bytes(self):
        documents = {}
        with patch.object(lsp_module, "MAX_TOTAL_DOCUMENT_BYTES", 3):
            process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///one.nova", "text": "ok"}},
            }, documents)
            second, _ = process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///two.nova", "text": "xy"}},
            }, documents)
        self.assertEqual(second[0]["params"]["diagnostics"][0]["code"], "nova.documentMemoryLimit")
        self.assertEqual(set(documents), {"file:///one.nova"})

    def test_lsp_rejects_excessively_nested_json_without_uncaught_recursion_error(self):
        nested = b"[" * 2000 + b"0" + b"]" * 2000
        raw = b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"nested":' + nested + b"}}"
        frame = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw
        with self.assertRaisesRegex(ValueError, "nesting exceeds"):
            read_message(io.BytesIO(frame))

    def test_lsp_ignores_brackets_inside_json_strings_when_counting_depth(self):
        message = {
            "jsonrpc": "2.0", "id": 4, "method": "initialize",
            "params": {"literal": "[" * 256 + "{not structural}]"},
        }
        raw = json.dumps(message).encode("utf-8")
        frame = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw
        with patch.object(lsp_module, "MAX_JSON_NESTING", 2):
            parsed = read_message(io.BytesIO(frame))
        self.assertEqual(parsed, message)

    def test_lsp_rejects_invalid_params_without_crashing_server(self):
        documents = {}
        outbound, stop = process_message({
            "jsonrpc": "2.0", "id": 7, "method": "textDocument/didOpen", "params": [],
        }, documents)
        self.assertFalse(stop)
        self.assertEqual(outbound[0]["error"]["code"], -32602)
        self.assertEqual(documents, {})

    def test_lsp_bounds_open_document_count_and_utf8_bytes(self):
        documents = {}
        with patch.object(lsp_module, "MAX_OPEN_DOCUMENTS", 1), \
             patch.object(lsp_module, "MAX_DOCUMENT_BYTES", 4):
            first, _ = process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///one.nova", "text": "ok"}},
            }, documents)
            self.assertEqual(documents, {"file:///one.nova": "ok"})
            too_large, _ = process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///one.nova", "text": "12345"}},
            }, documents)
            self.assertEqual(too_large[0]["params"]["diagnostics"][0]["code"], "nova.documentTooLarge")
            self.assertEqual(documents, {})
            process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///one.nova", "text": "ok"}},
            }, documents)
            second, _ = process_message({
                "jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": "file:///two.nova", "text": "ok"}},
            }, documents)
            self.assertEqual(second[0]["params"]["diagnostics"][0]["code"], "nova.tooManyOpenDocuments")
            self.assertEqual(set(documents), {"file:///one.nova"})

    def test_lsp_rejects_invalid_jsonrpc_request_ids(self):
        documents = {}
        for invalid_id in (None, True, 1.5, [], {}):
            outbound, stop = process_message({
                "jsonrpc": "2.0", "id": invalid_id, "method": "initialize",
            }, documents)
            self.assertFalse(stop)
            self.assertEqual(outbound[0]["error"]["code"], -32600)
            self.assertIsNone(outbound[0]["id"])

        # Integer and string IDs remain valid and are preserved exactly.
        for valid_id in (0, "request-1"):
            outbound, stop = process_message({
                "jsonrpc": "2.0", "id": valid_id, "method": "initialize",
            }, documents)
            self.assertFalse(stop)
            self.assertEqual(outbound[0]["id"], valid_id)
            self.assertIn("result", outbound[0])

        # A request with an invalid params shape still receives its typed error.
        outbound, _ = process_message({
            "jsonrpc": "2.0", "id": 2, "method": "initialize", "params": [],
        }, documents)
        self.assertEqual(outbound[0]["error"]["code"], -32602)

    def test_lsp_malformed_content_change_does_not_crash_server(self):
        documents = {"file:///workspace/main.nova": SOURCE}
        outbound, stop = process_message({
            "jsonrpc": "2.0", "method": "textDocument/didChange",
            "params": {
                "textDocument": {"uri": "file:///workspace/main.nova"},
                "contentChanges": [None],
            },
        }, documents)
        self.assertFalse(stop)
        self.assertEqual(
            outbound[0]["params"]["diagnostics"][0]["code"],
            "nova.invalidDocument",
        )
        self.assertNotIn("file:///workspace/main.nova", documents)

    def test_lsp_rejects_truncated_and_oversized_frames(self):
        with self.assertRaisesRegex(ValueError, "truncated"):
            read_message(io.BytesIO(b"Content-Length: 10\r\n\r\n{}"))
        with self.assertRaisesRegex(ValueError, "size limit"):
            read_message(io.BytesIO(b"Content-Length: 999999999\r\n\r\n"))


if __name__ == "__main__":
    unittest.main()
