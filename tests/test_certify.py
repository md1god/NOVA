import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from nova.certify import certify

class CertifyTests(unittest.TestCase):
    def test_exhaustive_certificate_pass(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'a':{'type':'bool'}, 'b':{'type':'bool'}},
            'property': {'op':'implies','left':{'var':'a'},'right':{'op':'or','args':[{'var':'a'},{'var':'b'}]}}
        }
        r = certify(spec)
        self.assertEqual(r['format'], 'nova.certificate/0.1')
        self.assertEqual(r['result'], 'pass')
        self.assertEqual(r['checked'], 4)
        self.assertEqual(len(r['digest']), 64)

    def test_counterexample_certificate(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'a':{'type':'bool'}, 'b':{'type':'bool'}},
            'property': {'op':'and','args':[{'var':'a'},{'var':'b'}]}
        }
        r = certify(spec)
        self.assertEqual(r['format'], 'nova.counterexample/0.1')
        self.assertIn('assignment', r)
        self.assertFalse(r['assignment']['a'] and r['assignment']['b'])
        self.assertEqual(len(r['digest']), 64)

    def test_finite_range_exhaustive(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'x':{'type':'i32_range','min':0,'max':5}},
            'property': {'op':'le','left':{'op':'mul','left':{'var':'x'},'right':{'var':'x'}}, 'right':{'const':25}}
        }
        r = certify(spec)
        self.assertEqual(r['format'], 'nova.certificate/0.1')
        self.assertEqual(r['checked'], 6)

    def test_empty_domain_rejected(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {},
            'property': {'const': True}
        }
        with self.assertRaises(ValueError):
            certify(spec)

    def test_i32_overflow_rejected(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'x':{'type':'i32_range','min':2147483647,'max':2147483647}},
            'property': {'op':'gt','left':{'op':'add','left':{'var':'x'},'right':{'const':1}}, 'right':{'const':0}}
        }
        with self.assertRaises(OverflowError):
            certify(spec)

    def test_cli_path_no_pythonpath_needed(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'a':{'type':'bool'}},
            'property': {'op':'or','args':[{'var':'a'},{'op':'not','arg':{'var':'a'}}]}
        }
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'cert.json'
            p.write_text(json.dumps(spec))
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            proc = subprocess.run([sys.executable, str(root / 'tools' / 'nova_certify.py'), str(p)], capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out['result'], 'pass')

class CertifyTypeTests(unittest.TestCase):
    def test_wrong_types_never_produce_a_certificate(self):
        one = {'const': 1}
        cases = {
            'float operand': {'op':'eq','left':{'op':'add','left':{'const':1.9},'right':{'const':0}},'right':one},
            'string property': {'const':'false'},
            'int as bool': {'op':'or','args':[one]},
            'mixed comparison': {'op':'eq','left':{'const':True},'right':one},
        }
        for name, prop in cases.items():
            with self.subTest(name), self.assertRaises((ValueError, OverflowError)):
                certify({'format':'nova.cert/0.1','vars':{'x':{'type':'bool'}},'property':prop})

    def test_enum_values_are_checked(self):
        for values in ([10**30], [1.5]):
            with self.subTest(values=values), self.assertRaises((ValueError, OverflowError)):
                certify({'format':'nova.cert/0.1','vars':{'x':{'type':'enum','values':values}},'property':{'const':True}})


if __name__ == '__main__':
    unittest.main()
