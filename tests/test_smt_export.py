import unittest
from nova.smt import contract_to_smt2_bool, solver_provenance

class SmtExportTests(unittest.TestCase):
    def test_export(self):
        s = contract_to_smt2_bool("c1", "x", "lt", "10")
        self.assertIn("(assert (not (< x 10)))", s)
        self.assertIn("(check-sat)", s)
    def test_provenance_shape(self):
        p = solver_provenance()
        self.assertIn("solvers", p)
        names = [s["name"] for s in p["solvers"]]
        self.assertEqual(names, ["z3","cvc5"])

if __name__ == "__main__":
    unittest.main()
