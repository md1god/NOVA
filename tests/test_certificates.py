import unittest
from nova.certificates import FiniteCertificate
class CertTests(unittest.TestCase):
    def test_exhaustive(self):
        FiniteCertificate('exhaustive','p',10).validate()
    def test_counterexample(self):
        FiniteCertificate('counterexample','p',10,{'x':1}).validate()
    def test_bad(self):
        with self.assertRaises(ValueError): FiniteCertificate('counterexample','p',10).validate()
if __name__=='__main__': unittest.main()
