import json, unittest
from nova.experiment import validate_experiment, canonical_digest

class ExperimentSchemaSliceTests(unittest.TestCase):
    def test_validate_minimal_experiment_shape(self):
        # Real API smoke: validate_experiment should reject incomplete shape deterministically.
        with self.assertRaises(Exception):
            validate_experiment({})
    def test_canonical_digest_stable(self):
        a = canonical_digest({'b':1,'a':2})
        b = canonical_digest({'a':2,'b':1})
        self.assertEqual(a,b)
        self.assertEqual(len(a),64)

if __name__ == '__main__':
    unittest.main()
