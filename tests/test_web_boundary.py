import unittest

from nova.web_boundary import allowed_imports, validate_import, JsImport


class WebBoundaryTests(unittest.TestCase):
    def test_allowed_imports_validate(self):
        imps = allowed_imports()
        self.assertEqual({i.capability for i in imps}, {"dom:read", "dom:write", "dom:events"})

    def test_reject_non_dom_capability(self):
        with self.assertRaises(ValueError):
            validate_import(JsImport("nova_dom", "x", ("i32",), (), "fs:read"))


if __name__ == "__main__":
    unittest.main()
