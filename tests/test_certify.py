import json, subprocess, sys, unittest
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

    def test_cli_path(self):
        spec = {
            'format':'nova.cert/0.1',
            'vars': {'a':{'type':'bool'}},
            'property': {'op':'or','args':[{'var':'a'},{'op':'not','arg':{'var':'a'}}]}
        }
        p = Path(' /tmp/cert.json'.strip())
        p.write_text(json.dumps(spec))
        env = dict(**__import__('os').environ)
        root = Path(__file__).resolve().parents[1]
        env['PYTHONPATH'] = str(root / 'src')
        proc = subprocess.run([sys.executable, str(root / 'tools' / 'nova_certify.py'), str(p)], capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out['result'], 'pass')

if __name__ == '__main__':
    unittest.main()
