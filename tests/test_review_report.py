import unittest
from nova.review_report import validate_review_report

class ReviewReportTests(unittest.TestCase):
    def test_valid_report(self):
        obj = {
            "reviewer": "external-auditor",
            "independent": True,
            "commit": "abc123",
            "date": "2027-01-01",
            "scope": ["architecture", "security"],
            "findings": [{"severity":"low","component":"sandbox","description":"x","disposition":"fixed"}],
        }
        self.assertEqual(validate_review_report(obj), [])

    def test_invalid_report(self):
        errs = validate_review_report({"independent": False, "findings": "nope"})
        self.assertTrue(any("independent must be true" in e for e in errs))
        self.assertTrue(any("missing:reviewer" in e for e in errs))

if __name__ == "__main__":
    unittest.main()
