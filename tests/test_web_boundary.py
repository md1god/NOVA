import unittest

from nova.web_boundary import allowed_imports, validate_import, JsImport


class WebBoundaryTests(unittest.TestCase):
    def test_allowed_imports_validate(self):
        imps = allowed_imports()
        self.assertEqual({i.capability for i in imps}, {"dom:read", "dom:write", "dom:events"})

    def test_reject_non_dom_capability(self):
        with self.assertRaises(ValueError):
            validate_import(JsImport("nova_dom", "x", ("i32",), (), "fs:read"))

    def test_reject_empty_and_unrecognized_dom_capabilities(self):
        for capability in ("dom:", "dom:arbitrary_admin", "dom:read\\n(assert true)"):
            with self.subTest(capability=capability), self.assertRaises(ValueError):
                validate_import(JsImport("nova_dom", "x", ("i32",), (), capability))

    def test_reject_unsupported_result_types(self):
        with self.assertRaisesRegex(ValueError, "result type"):
            validate_import(JsImport("nova_dom", "x", ("i32",), ("externref",), "dom:read"))

    def test_reject_non_tuple_signature_fields(self):
        with self.assertRaisesRegex(ValueError, "param type"):
            validate_import(JsImport("nova_dom", "x", ["i32"], (), "dom:read"))


if __name__ == "__main__":
    unittest.main()
