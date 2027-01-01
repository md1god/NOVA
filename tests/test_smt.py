import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    import z3 as _z3  # noqa: F401
    HAVE_Z3 = True
except Exception:
    HAVE_Z3 = False

from nova.smt import check_smt, selected_contracts  # noqa: E402

INT32_MIN = -(2 ** 31)
INT32_MAX = 2 ** 31 - 1


def _overflow_abs(v: int) -> bool:
    return v < INT32_MIN or v > INT32_MAX


@unittest.skipUnless(HAVE_Z3, "z3-solver not installed; install optional extra .[smt]")
class SmtTests(unittest.TestCase):
    def test_selected_contracts_have_solver_provenance_and_expected_statuses(self):
        results = [check_smt(spec) for spec in selected_contracts()]
        names = {r['name'] for r in results}
        self.assertIn('i32_add_commutative', names)
        self.assertIn('i32_mul_commutative', names)
        self.assertIn('i32_add_no_signed_overflow_universal', names)
        self.assertIn('i32_divisor_zero_is_possible', names)
        by = {r['name']: r for r in results}
        for r in results:
            self.assertEqual(r['format'], 'nova.smt.result/0.1')
            self.assertEqual(r['solver'], 'z3')
            self.assertTrue(r['solver_version'])
            self.assertTrue(r['digest'])
        self.assertEqual(by['i32_add_commutative']['status'], 'proved')
        self.assertIsNone(by['i32_add_commutative']['counterexample'])
        self.assertEqual(by['i32_mul_commutative']['status'], 'proved')
        ov = by['i32_add_no_signed_overflow_universal']
        self.assertEqual(ov['status'], 'counterexample')
        a = ov['counterexample']['a']
        b = ov['counterexample']['b']
        self.assertTrue(_overflow_abs(a + b))
        dz = by['i32_divisor_zero_is_possible']
        self.assertEqual(dz['status'], 'counterexample')
        self.assertEqual(dz['counterexample']['b'], 0)

    def test_signed_add_overflow_check_includes_underflow(self):
        # "two negatives never overflow" must NOT be proved: underflow is a counterexample.
        spec = {
            'format': 'nova.smt/0.1',
            'name': 'two_negatives_never_overflow',
            'vars': {'a': {'type': 'i32'}, 'b': {'type': 'i32'}},
            'property': {
                'op': 'implies',
                'left': {
                    'op': 'and',
                    'args': [
                        {'op': 'lt', 'left': {'var': 'a'}, 'right': {'const': 0}},
                        {'op': 'lt', 'left': {'var': 'b'}, 'right': {'const': 0}},
                    ],
                },
                'right': {'op': 'not', 'arg': {'op': 'overflow_add', 'left': {'var': 'a'}, 'right': {'var': 'b'}}},
            },
        }
        r = check_smt(spec)
        self.assertEqual(r['status'], 'counterexample')
        a = r['counterexample']['a']
        b = r['counterexample']['b']
        self.assertLess(a, 0)
        self.assertLess(b, 0)
        self.assertTrue(_overflow_abs(a + b))

    def test_signed_sub_overflow_checks_both_directions(self):
        spec = {
            'format': 'nova.smt/0.1',
            'name': 'sub_no_overflow_universal',
            'vars': {'a': {'type': 'i32'}, 'b': {'type': 'i32'}},
            'property': {'op': 'not', 'arg': {'op': 'overflow_sub', 'left': {'var': 'a'}, 'right': {'var': 'b'}}},
        }
        r = check_smt(spec)
        self.assertEqual(r['status'], 'counterexample')
        a = r['counterexample']['a']
        b = r['counterexample']['b']
        self.assertTrue(_overflow_abs(a - b))

    def test_signed_mul_and_div_overflow_detected(self):
        mul = {
            'format': 'nova.smt/0.1',
            'name': 'mul_no_overflow_universal',
            'vars': {'a': {'type': 'i32'}, 'b': {'type': 'i32'}},
            'property': {'op': 'not', 'arg': {'op': 'overflow_mul', 'left': {'var': 'a'}, 'right': {'var': 'b'}}},
        }
        r = check_smt(mul)
        self.assertEqual(r['status'], 'counterexample')
        a = r['counterexample']['a']
        b = r['counterexample']['b']
        self.assertTrue(_overflow_abs(a * b))

        div = {
            'format': 'nova.smt/0.1',
            'name': 'div_no_overflow_universal',
            'vars': {'a': {'type': 'i32'}, 'b': {'type': 'i32'}},
            'property': {'op': 'not', 'arg': {'op': 'overflow_div', 'left': {'var': 'a'}, 'right': {'var': 'b'}}},
        }
        rd = check_smt(div)
        self.assertEqual(rd['status'], 'counterexample')
        self.assertEqual(rd['counterexample'], {'a': INT32_MIN, 'b': -1})

    def test_out_of_range_constants_are_rejected(self):
        def spec_with_const(value):
            return {
                'format': 'nova.smt/0.1',
                'name': 'const_range',
                'vars': {'a': {'type': 'i32'}},
                'property': {'op': 'eq', 'left': {'op': 'add', 'left': {'var': 'a'}, 'right': {'const': value}}, 'right': {'var': 'a'}},
            }
        with self.assertRaises(ValueError):
            check_smt(spec_with_const(INT32_MAX + 1))
        with self.assertRaises(ValueError):
            check_smt(spec_with_const(INT32_MIN - 1))
        with self.assertRaises(ValueError):
            check_smt(spec_with_const(2 ** 40))
        # boundary values are accepted
        spec = {
            'format': 'nova.smt/0.1',
            'name': 'boundaries',
            'vars': {'a': {'type': 'i32'}},
            'property': {
                'op': 'and',
                'args': [
                    {'op': 'le', 'left': {'var': 'a'}, 'right': {'const': INT32_MAX}},
                    {'op': 'ge', 'left': {'var': 'a'}, 'right': {'const': INT32_MIN}},
                ],
            },
        }
        self.assertEqual(check_smt(spec)['status'], 'proved')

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