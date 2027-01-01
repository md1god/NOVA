import unittest
from nova.i18n_accessibility import LocaleBundle, check_accessibility_label, check_contrast_ratio

class I18nAccessibilityTests(unittest.TestCase):
    def test_locale_bundle(self):
        b = LocaleBundle("en", {"hello":"Hello"})
        self.assertEqual(b.get("hello"), "Hello")
    def test_accessibility(self):
        self.assertEqual(check_accessibility_label("Run"), [])
        self.assertTrue(check_accessibility_label(""))
        self.assertTrue(check_contrast_ratio(1.0, 0.0))
        self.assertFalse(check_contrast_ratio(0.7, 0.6))

if __name__=='__main__': unittest.main()
