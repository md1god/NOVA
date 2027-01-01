import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _ensure_z3():
    try:
        import z3  # noqa: F401
        return
    except Exception:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'z3-solver'])


_ensure_z3()

from nova.smt import check_smt, selected_contracts  # noqa: E402


class SmtTests(unittest.TestCase):
    def test_selected_contracts_have_solver_provenance_and_expected_statuses(self):
        results = [check_smt(spec) for spec in selected_contracts()]
        names = {r['name'] for r in results}
        self.assertIn('i32_add_commutative', names)
        self.assertIn('i32_mul_commutative', names)
        self.assertIn('i32_add_no_signed_overflow_universal', names)
        self.assertIn('i32_divisor_zero_is_possible', names)
        by = {r['name']: r for r in results}
        # provenance
        for r in results:
            self.assertEqual(r['format'], 'nova.smt.result/0.1')
            self.assertEqual(r['solver'], 'z3')
            self.assertTrue(r['solver_version'])
            self.assertTrue(r['digest'])
        # proved contracts
        self.assertEqual(by['i32_add_commutative']['status'], 'proved')
        self.assertIsNone(by['i32_add_commutative']['counterexample'])
        self.assertEqual(by['i32_mul_commutative']['status'], 'proved')
        # counterexample contracts
        ov = by['i32_add_no_signed_overflow_universal']
        self.assertEqual(ov['status'], 'counterexample')
        self.assertIsInstance(ov['counterexample'], dict)
        # witness should actually overflow signed i32 add
        a = ov['counterexample']['a']
        b = ov['counterexample']['b']
        s = a + b
        self.assertTrue(s < -(2**31) or s > 2**31 - 1)
        dz = by['i32_divisor_zero_is_possible']
        self.assertEqual(dz['status'], 'counterexample')
        self.assertEqual(dz['counterexample']['b'], 0)

    def test_cli_all_selected_real_path(self):
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        proc = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_smt.py'), '--all-selected'],
                              capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out['format'], 'nova.smt.batch/0.1')
        self.assertTrue(any(r['status'] == 'proved' for r in out['results']))
        self.assertTrue(any(r['status'] == 'counterexample' for r in out['results']))
        self.assertTrue(all(r['solver'] == 'z3' and r['solver_version'] for r in out['results']))

    def test_custom_contract_file(self):
        spec = {
            'format': 'nova.smt/0.1',
            'name': 'sub_self_zero',
            'vars': {'a': {'type': 'i32'}},
            'property': {'op': 'eq', 'left': {'op': 'sub', 'left': {'var': 'a'}, 'right': {'var': 'a'}}, 'right': {'const': 0}},
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'c.json'
            p.write_text(json.dumps(spec), encoding='utf-8')
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            proc = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_smt.py'), str(p)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out['status'], 'proved')
            self.assertEqual(out['solver'], 'z3')


if __name__ == '__main__':
    unittest.main()