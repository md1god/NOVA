import unittest

from nova.runtime import RetryPolicy


class RetryPolicyTests(unittest.TestCase):
    def test_retry_decision(self):
        p = RetryPolicy(3, ('timeout','error'))
        self.assertTrue(p.should_retry(1,'timeout'))
        self.assertFalse(p.should_retry(3,'timeout'))
        self.assertFalse(p.should_retry(1,'fatal'))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            RetryPolicy(0).validate()


if __name__ == '__main__':
    unittest.main()
