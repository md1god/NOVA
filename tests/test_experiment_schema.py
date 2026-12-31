import unittest
from nova.experiment import ExperimentSpec
from nova.archive import digest_record
class ExpTests(unittest.TestCase):
    def test_spec(self):
        e=ExperimentSpec('e1','x>0','data.csv',42); e.validate()
        self.assertEqual(len(digest_record({'name':e.name,'seed':e.seed})),64)
    def test_bad(self):
        with self.assertRaises(ValueError): ExperimentSpec('','h','d',1).validate()
if __name__=='__main__': unittest.main()
