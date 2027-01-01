import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nova.graph_view import (
    build_graph_view,
    build_module_view,
    build_source_machine_inspection,
    build_source_to_c_inspection,
)

ROOT = Path(__file__).resolve().parents[1]


def _sample_module():
    return {
        'format': 'nova.graph/0.1',
        'module': 'demo',
        'graphs': [{
            'name': 'main',
            'nodes': [
                {'id': 'a', 'op': 'core.const', 'version': 1, 'inputs': {}, 'outputs': {'value': 'i32'}, 'attributes': {'value': 1}},
                {'id': 'b', 'op': 'core.const', 'version': 1, 'inputs': {}, 'outputs': {'value': 'i32'}, 'attributes': {'value': 2}},
                {'id': 'sum', 'op': 'core.i32.add.checked', 'version': 1,
                 'inputs': {'left': 'a.value', 'right': 'b.value'}, 'outputs': {'value': 'i32'}, 'attributes': {}},
            ],
            'outputs': {'out': 'sum.value'},
        }],
    }


class GraphVisualizerTests(unittest.TestCase):
    def test_build_graph_view_is_deterministic(self):
        graph = {
            'name': 'g',
            'nodes': [
                {'id': 'b', 'op': 'core.i32.add.checked', 'inputs': {'left': 'a.value', 'right': 'a.value'}, 'outputs': {'value': 'i32'}},
                {'id': 'a', 'op': 'core.const', 'args': {'value': 1}, 'outputs': {'value': 'i32'}},
            ],
        }
        v1 = build_graph_view(graph)
        v2 = build_graph_view(graph)
        self.assertEqual(v1, v2)
        self.assertEqual(v1['format'], 'nova.graph-view/0.1')
        self.assertEqual(v1['order'], ['a', 'b'])
        self.assertEqual(v1['waves'], [['a'], ['b']])
        self.assertEqual(v1['edges'][0]['from'], 'a')
        self.assertEqual(v1['edges'][0]['to'], 'b')

    def test_build_module_view(self):
        module = {'module': 'm', 'graphs': [{'name': 'g', 'nodes': []}]}
        view = build_module_view(module)
        self.assertEqual(view['format'], 'nova.module-graph-view/0.1')
        self.assertEqual(view['graphs'][0]['name'], 'g')

    def test_web_assets_exist(self):
        root = Path(__file__).resolve().parents[1]
        for name in ['web/graph-viewer.html', 'web/graph-viewer.js', 'web/graph-viewer.css']:
            p = root / name
            self.assertTrue(p.exists(), name)
            self.assertIn('graph', p.read_text(encoding='utf-8').lower())
        html = (root / 'web/graph-viewer.html').read_text(encoding='utf-8').lower()
        self.assertIn('source-to-machine inspection', html)

    def test_source_to_machine_inspection_maps_source_nodes_to_machine_steps(self):
        graph = {
            'name': 'g',
            'nodes': [
                {'id': 'sum', 'op': 'core.i32.add.checked', 'inputs': {'left': 'a.value', 'right': 'b.value'}, 'outputs': {'value': 'i32'},
                 'source': {'src': 'main.nova', 'line': 3, 'col': 1}},
                {'id': 'a', 'op': 'core.const', 'args': {'value': 1}, 'outputs': {'value': 'i32'},
                 'source': {'src': 'main.nova', 'line': 1, 'col': 1}},
                {'id': 'b', 'op': 'core.const', 'args': {'value': 2}, 'outputs': {'value': 'i32'},
                 'source': {'src': 'main.nova', 'line': 2, 'col': 1}},
            ],
        }
        insp = build_source_machine_inspection(graph)
        self.assertEqual(insp['format'], 'nova.source-machine-inspection/0.1')
        self.assertEqual(insp['order'], ['a', 'b', 'sum'])
        steps = insp['steps']
        self.assertEqual([s['step'] for s in steps], [1, 2, 3])
        self.assertEqual([s['source_node'] for s in steps], ['a', 'b', 'sum'])
        by_node = {s['source_node']: s for s in steps}
        self.assertEqual(by_node['a']['source']['line'], 1)
        self.assertEqual(by_node['sum']['reads']['left'], 'a.value')
        self.assertEqual(by_node['sum']['writes']['value'], 'i32')
        self.assertEqual(by_node['sum']['wave'], 1)
        view = build_graph_view(graph)
        self.assertEqual(view['inspection']['steps'][-1]['source_node'], 'sum')

    def test_cli_real_path_emits_graph_view_and_inspection(self):
        module = _sample_module()
        with tempfile.TemporaryDirectory() as td:
            mod = Path(td) / 'mod.json'
            mod.write_text(json.dumps(module), encoding='utf-8')
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            proc = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_graph.py'), str(mod), '--graph', 'main'],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            view = json.loads(proc.stdout)
            self.assertEqual(view['format'], 'nova.graph-view/0.1')
            self.assertEqual(view['order'], ['a', 'b', 'sum'])
            self.assertIn('inspection', view)
            proc2 = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_graph.py'), str(mod), '--graph', 'main', '--inspect'],
                                   capture_output=True, text=True, env=env)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            insp = json.loads(proc2.stdout)
            self.assertEqual(insp['format'], 'nova.source-machine-inspection/0.1')
            self.assertEqual(insp['steps'][2]['source_node'], 'sum')

    def test_source_nodes_map_to_c_backend_output(self):
        module = _sample_module()
        insp = build_source_to_c_inspection(module, 'main')
        self.assertEqual(insp['format'], 'nova.source-to-c-inspection/0.1')
        self.assertEqual(insp['backend'], 'c-reference')
        by_node = {m['source_node']: m for m in insp['mappings']}
        self.assertEqual(set(by_node), {'a', 'b', 'sum'})
        # each source node maps to a C symbol and concrete C lines in generated C
        self.assertEqual(by_node['a']['c_symbol'], 'n0')
        self.assertEqual(by_node['b']['c_symbol'], 'n1')
        self.assertEqual(by_node['sum']['c_symbol'], 'n2')
        c_lines = insp['c_source'].splitlines()
        for nid, sym in [('a', 'n0'), ('b', 'n1'), ('sum', 'n2')]:
            m = by_node[nid]
            self.assertTrue(m['c_line_numbers'], nid)
            # mapped line numbers actually contain the C symbol in C backend output
            self.assertTrue(any(sym in c_lines[i - 1] for i in m['c_line_numbers']), (nid, m))
        # the add node maps to actual C statements emitted by the C backend
        sum_text = '\n'.join(c_lines[i - 1] for i in by_node['sum']['c_line_numbers'])
        self.assertIn('n2', sum_text)
        self.assertTrue(any('wide_n2' in c_lines[i - 1] or 'int32_t n2' in c_lines[i - 1] for i in by_node['sum']['c_line_numbers']))

    def test_cli_c_inspect_real_path(self):
        module = _sample_module()
        with tempfile.TemporaryDirectory() as td:
            mod = Path(td) / 'mod.json'
            mod.write_text(json.dumps(module), encoding='utf-8')
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            proc = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_graph.py'), str(mod), '--graph', 'main', '--c-inspect'],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            insp = json.loads(proc.stdout)
            self.assertEqual(insp['format'], 'nova.source-to-c-inspection/0.1')
            self.assertEqual(insp['backend'], 'c-reference')
            syms = {m['source_node']: m['c_symbol'] for m in insp['mappings']}
            self.assertEqual(syms['sum'], 'n2')


class SourceToCSymbolTests(unittest.TestCase):
    def test_symbol_n1_does_not_claim_lines_of_n10_and_n11(self):
        nodes = [{'id': f'c{i:02d}', 'op': 'core.const', 'version': 1, 'inputs': {},
                  'outputs': {'value': 'i32'}, 'attributes': {'value': i}} for i in range(12)]
        module = {'format': 'nova.graph/0.1', 'module': 'm',
                  'graphs': [{'name': 'main', 'nodes': nodes, 'outputs': {'o': 'c11.value'}}]}
        result = build_source_to_c_inspection(module, 'main')
        lines = result['c_source'].splitlines()
        second = result['mappings'][1]
        self.assertTrue(second['c_line_numbers'])
        for number in second['c_line_numbers']:
            self.assertRegex(lines[number - 1], r'\bn1\b|\bc01\b')

if __name__ == '__main__':
    unittest.main()