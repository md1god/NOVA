import json, math, subprocess, sys, unittest
from pathlib import Path

from nova.core import execute_module

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def mod(nodes, outputs, name='m'):
    return {'format':'nova.graph/0.1','module':name,'graphs':[{'name':'main','nodes':nodes,'outputs':outputs}]}


def const(nid, typ, val):
    return {'id':nid,'op':'core.const','version':1,'inputs':{},'outputs':{'value':typ},'attributes':{'value':val}}


class ScientificOracleTests(unittest.TestCase):
    def test_i32_arithmetic_matches_python_oracle(self):
        cases = [
            ('core.i32.add.checked', 7, 6, 13),
            ('core.i32.sub.checked', 7, 6, 1),
            ('core.i32.mul.checked', 7, 6, 42),
        ]
        for op,a,b,expected in cases:
            m=mod([const('a','i32',a), const('b','i32',b),
                   {'id':'r','op':op,'version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}}],
                  {'out':'r.value'})
            self.assertEqual(execute_module(m)['out'], expected)

    def test_f64_arithmetic_matches_python_oracle(self):
        m=mod([const('a','f64',1.5), const('b','f64',2.25),
               {'id':'r','op':'core.f64.add','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'f64'}}],
              {'out':'r.value'})
        got=execute_module(m)['out']
        self.assertTrue(math.isclose(got, 3.75, rel_tol=0, abs_tol=1e-12))

    def test_cross_language_python_reference(self):
        # independent oracle: Python computes same expression
        py = subprocess.run([sys.executable,'-c','a=7;b=6;print((a+b)*3)'], capture_output=True, text=True)
        self.assertEqual(py.returncode,0)
        expected=int(py.stdout.strip())
        m=mod([const('a','i32',7), const('b','i32',6), const('three','i32',3),
               {'id':'sum','op':'core.i32.add.checked','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}},
               {'id':'prod','op':'core.i32.mul.checked','version':1,'inputs':{'left':'sum.value','right':'three.value'},'outputs':{'value':'i32'}}],
              {'result':'prod.value'})
        self.assertEqual(execute_module(m)['result'], expected)

    def test_bool_ops_match_python_oracle(self):
        # Exhaustive truth-table oracle comparison (independent Python semantics).
        for a in (False, True):
            for b in (False, True):
                for op, expected in (
                    ('core.bool.and', (a and b)),
                    ('core.bool.or', (a or b)),
                ):
                    m=mod([const('a','bool',a), const('b','bool',b),
                           {'id':'r','op':op,'version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'bool'}}],
                          {'out':'r.value'})
                    self.assertEqual(execute_module(m)['out'], expected, (op,a,b))
        for a in (False, True):
            m=mod([const('a','bool',a),
                   {'id':'r','op':'core.bool.not','version':1,'inputs':{'value':'a.value'},'outputs':{'value':'bool'}}],
                  {'out':'r.value'})
            self.assertEqual(execute_module(m)['out'], (not a), ('not', a))

    def test_cross_language_node_oracle(self):
        # independent cross-language oracle: Node.js computes same expressions
        cases = [
            ('const a=7,b=6; console.log((a+b)*3)',  # add+mul
             mod([const('a','i32',7), const('b','i32',6), const('three','i32',3),
                  {'id':'sum','op':'core.i32.add.checked','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}},
                  {'id':'prod','op':'core.i32.mul.checked','version':1,'inputs':{'left':'sum.value','right':'three.value'},'outputs':{'value':'i32'}}],
                 {'result':'prod.value'}), 'result'),
            ('const a=20,b=3; console.log(a-b)',  # sub
             mod([const('a','i32',20), const('b','i32',3),
                  {'id':'r','op':'core.i32.sub.checked','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}}],
                 {'result':'r.value'}), 'result'),
            ('const a=7,b=2; console.log(a/b)',  # division (f64)
             mod([const('a','f64',7.0), const('b','f64',2.0),
                  {'id':'r','op':'core.f64.div','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'f64'}}],
                 {'result':'r.value'}), 'result'),
        ]
        for expr, module, outk in cases:
            node = subprocess.run(['node','-e', expr], capture_output=True, text=True)
            self.assertEqual(node.returncode, 0, node.stderr)
            expected = float(node.stdout.strip()) if '.' in node.stdout.strip() else int(node.stdout.strip())
            got = execute_module(module)[outk]
            if isinstance(expected, float):
                self.assertTrue(math.isclose(got, expected, rel_tol=0, abs_tol=1e-12), (expr, got, expected))
            else:
                self.assertEqual(got, expected, (expr, got, expected))

        # overflow boundary: NOVA checked add rejects overflow (independent of Node's JS number semantics)
        overflow = mod([const('a','i32',2147483647), const('b','i32',1),
                        {'id':'r','op':'core.i32.add.checked','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}}],
                       {'result':'r.value'})
        with self.assertRaises(Exception):
            execute_module(overflow)
        # cross-language reference confirms the mathematical sum is outside i32 range
        node = subprocess.run(['node','-e','console.log(2147483647+1)'], capture_output=True, text=True)
        self.assertEqual(node.returncode, 0, node.stderr)
        self.assertEqual(int(node.stdout.strip()), 2147483648)


class ScientificOracleHarnessTests(unittest.TestCase):
    def test_tool_api_runs_nova_vs_independent_reference(self):
        import scientific_oracles

        report = scientific_oracles.run_all()
        self.assertTrue(report['ok'], report)
        self.assertGreaterEqual(report['count'], 8)
        names = {r['name'] for r in report['results']}
        self.assertIn('f64a_dot', names)
        self.assertIn('f64m_matmul', names)
        self.assertIn('signal_fir_filter', names)

    def test_fir_reference_does_not_call_the_code_under_test(self):
        from unittest import mock
        import scientific_oracles

        with mock.patch.object(scientific_oracles, 'fir_filter', lambda samples, kernel: (0.0,) * 7):
            report = scientific_oracles.run_all()
        failed = [r['name'] for r in report['results'] if not r['ok']]
        self.assertEqual(failed, ['signal_fir_filter'])

    def test_cross_language_node_reference_harness(self):
        import scientific_oracles

        report = scientific_oracles.run_cross_language()
        self.assertTrue(report['ok'], report)
        self.assertGreaterEqual(report['count'], 4)
        self.assertTrue(any(r['name'] == 'i32_chain_mul' for r in report['results']))

    def test_cli_and_benchmark_runner(self):
        tool = subprocess.run(
            [sys.executable, str(ROOT / 'tools/scientific_oracles.py'), '--check', '--cross-language', '--json'],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(tool.returncode, 0, tool.stdout + tool.stderr)
        payload = json.loads(tool.stdout)
        self.assertTrue(payload['ok'])
        self.assertTrue(payload['nova_vs_reference']['ok'])
        self.assertTrue(payload['node_vs_reference']['ok'])

        bench = subprocess.run(
            [sys.executable, str(ROOT / 'benchmarks/scientific/run_oracles.py'), '--json'],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(bench.returncode, 0, bench.stdout + bench.stderr)
        bench_payload = json.loads(bench.stdout)
        self.assertTrue(bench_payload['ok'])

        manifest = json.loads((ROOT / 'benchmarks/scientific/oracles.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['format'], 'nova-scientific-oracles/0.1')
        self.assertEqual(manifest['harness'], 'tools/scientific_oracles.py')
        self.assertGreaterEqual(len(manifest['cases']), 8)


if __name__ == '__main__':
    unittest.main()
