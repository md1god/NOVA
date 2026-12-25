import unittest

from nova import core, pybackend, text, wasm
from nova.errors import NovaError


def _str_module(value="hello"):
    return {
        "format": "nova.graph/0.1",
        "module": "str_demo",
        "graphs": [{
            "name": "main",
            "nodes": [
                {"id": "s", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": value}},
            ],
            "outputs": {"value": "s.value"},
        }],
    }


class StrTypeTests(unittest.TestCase):
    def test_str_const_roundtrip(self):
        self.assertEqual(core.execute_module(_str_module("\u0645\u0631\u062d\u0628\u0627")), {"value": "\u0645\u0631\u062d\u0628\u0627"})

    def test_str_input_output(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "name", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {}},
                ],
                "outputs": {"name": "name.value"},
            }],
        }
        self.assertEqual(core.execute_module(module, inputs={"name": "NOVA"}), {"name": "NOVA"})

    def test_str_input_rejects_non_string(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "name", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {}},
                ],
                "outputs": {"name": "name.value"},
            }],
        }
        with self.assertRaisesRegex(NovaError, "must be str"):
            core.execute_module(module, inputs={"name": 1})

    def test_str_const_rejects_non_string(self):
        with self.assertRaisesRegex(NovaError, "Unicode string constant"):
            core.validate_module(_str_module(123))

    def test_str_eq(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": "abc"}},
                    {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": "abc"}},
                    {"id": "c", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": "abd"}},
                    {"id": "eq", "op": "core.str.eq", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                    {"id": "ne", "op": "core.str.eq", "version": 1, "inputs": {"left": "a.value", "right": "c.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                ],
                "outputs": {"eq": "eq.value", "ne": "ne.value"},
            }],
        }
        self.assertEqual(core.execute_module(module), {"eq": True, "ne": False})

    def test_normalize_arabic_arabic_1(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "raw", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": "\u0623\u064e\u0647\u0652\u0644\u064b\u0627"}},
                    {"id": "norm", "op": "core.str.normalize_arabic.arabic_1", "version": 1, "inputs": {"value": "raw.value"}, "outputs": {"value": "str"}, "attributes": {}},
                ],
                "outputs": {"value": "norm.value"},
            }],
        }
        self.assertEqual(core.execute_module(module), {"value": "\u0627\u0647\u0644\u0627"})

    def test_normalize_arabic_arabic_1_cases(self):
        cases = {
            "\u0623\u062d\u0645\u062f": "\u0627\u062d\u0645\u062f",
            "\u0625\u064a\u0645\u0627\u0646": "\u0627\u064a\u0645\u0627\u0646",
            "\u0622\u0645\u0646\u0629": "\u0627\u0645\u0646\u0647",
            "\u0671\u0644\u0644\u0647": "\u0627\u0644\u0644\u0647",
            "\u0645\u064e\u0640\u062f\u0652\u0631\u064e\u0633\u064e\u0629": "\u0645\u062f\u0631\u0633\u0647",
            "\u0639\u064e\u0644\u064e\u0649": "\u0639\u0644\u064a",
            "\u0627\u0644\u0633\u0651\u064e\u0644\u0627\u0645": "\u0627\u0644\u0633\u0644\u0627\u0645",
            "": "",
            "hello 123": "hello 123",
        }
        for raw, expected in cases.items():
            module = {
                "format": "nova.graph/0.1",
                "graphs": [{
                    "name": "main",
                    "nodes": [
                        {"id": "raw", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "str"}, "attributes": {"value": raw}},
                        {"id": "norm", "op": "core.str.normalize_arabic.arabic_1", "version": 1, "inputs": {"value": "raw.value"}, "outputs": {"value": "str"}, "attributes": {}},
                    ],
                    "outputs": {"value": "norm.value"},
                }],
            }
            self.assertEqual(core.execute_module(module), {"value": expected}, (raw, expected))

    def test_normalize_arabic_versioned_form_name(self):
        self.assertEqual(core.ARABIC_NORMALIZATION_FORM, "arabic_1")
        self.assertEqual(core.normalize_arabic("\u0623", "arabic_1"), "\u0627")
        with self.assertRaisesRegex(NovaError, "Unsupported Arabic normalization form"):
            core.normalize_arabic("\u0623", "arabic-2")

    def test_text_parses_str_const_and_op(self):
        src = '''
module m
graph main {
  raw: str = const "\u0623\u064e\u0647\u0652\u0644\u064b\u0627"
  norm: str = core.str.normalize_arabic.arabic_1(value: raw)
  expected: str = const "\u0627\u0647\u0644\u0627"
  same: bool = core.str.eq(left: norm, right: expected)
  out same = same
}
'''
        module = text.parse_text(src)
        self.assertEqual(core.execute_module(module), {"same": True})

    def test_pybackend_supports_str(self):
        src = '''
module m
graph main {
  raw: str = const "\u0645\u064e\u0640\u062f\u0652\u0631\u064e\u0633\u064e\u0629"
  norm: str = core.str.normalize_arabic.arabic_1(value: raw)
  out value = norm
}
'''
        module = text.parse_text(src)
        self.assertEqual(pybackend.execute_module_compiled(module), {"value": "\u0645\u062f\u0631\u0633\u0647"})

    def test_wasm_fails_closed_for_str(self):
        module = _str_module("hello")
        with self.assertRaises(NovaError):
            wasm.compile_graph(module)

    def test_wasm_fails_closed_for_str_op(self):
        module = text.parse_text('''
module m
graph main {
  a: str = const "a"
  b: str = const "b"
  eq: bool = core.str.eq(left: a, right: b)
  out eq = eq
}
''')
        with self.assertRaises(NovaError):
            wasm.compile_graph(module)


if __name__ == "__main__":
    unittest.main()
