import unittest
from types import SimpleNamespace
from unittest.mock import patch

from nova import smt
from nova.smt import contract_to_smt2_bool, solver_provenance

class SmtExportTests(unittest.TestCase):
    def test_export(self):
        s = contract_to_smt2_bool("c1", "x", "lt", "10")
        self.assertEqual(
            s,
            "; contract c1\n(assert (not (< x 10)))\n(check-sat)\n",
        )
    def test_provenance_shape(self):
        p = solver_provenance()
        self.assertIn("solvers", p)
        names = [s["name"] for s in p["solvers"]]
        self.assertEqual(names, ["z3","cvc5"])

    def test_provenance_uses_resolved_executable(self):
        with patch.object(smt._shutil, "which", side_effect=lambda name: f"/opt/bin/{name}"), \\
             patch.object(smt.subprocess, "run", return_value=SimpleNamespace(
                 stdout="solver version 1", stderr="", returncode=0
             )) as run:
            result = solver_provenance()
        self.assertEqual(result["solvers"][0]["version"], ["solver version 1"])
        self.assertEqual(run.call_args_list[0].args[0], ["/opt/bin/z3", "--version"])

    def test_export_rejects_smtlib_injection(self):
        for value in ("name\\n(assert false)", "x)\\n(check-sat)", "x y"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                contract_to_smt2_bool(value, "x", "eq", "0")
        with self.assertRaises(ValueError):
            contract_to_smt2_bool("safe", "x", "eq", "0)\\n(assert false)")

if __name__ == "__main__":
    unittest.main()
