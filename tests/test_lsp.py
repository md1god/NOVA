import unittest

from nova.lsp import diagnose_text


class LspDiagnosticsTests(unittest.TestCase):
    def test_valid_source_no_diagnostics(self):
        r = diagnose_text("module m\ngraph main {\n  x: i32 = const 1\n  out out0 = x\n}\n")
        self.assertEqual(r['diagnostics'], [])

    def test_invalid_source_returns_diagnostic(self):
        r = diagnose_text("module m\ngraph main {\n  nope\n}\n", uri='x.nova')
        self.assertEqual(r['uri'], 'x.nova')
        self.assertEqual(len(r['diagnostics']), 1)
        self.assertIn('message', r['diagnostics'][0])
        self.assertEqual(r['diagnostics'][0]['source'], 'nova')


if __name__ == '__main__':
    unittest.main()
