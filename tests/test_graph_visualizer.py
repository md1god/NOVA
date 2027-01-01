import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nova.graph_view import build_graph_view, build_module_view, build_source_machine_inspection

ROOT = Path(__file__).resolve().parents[1]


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
        # source-to-machine inspection is surfaced in the viewer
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
        # machine step includes source location and read/write mapping
        by_node = {s['source_node']: s for s in steps}
        self.assertEqual(by_node['a']['source']['line'], 1)
        self.assertEqual(by_node['sum']['reads']['left'], 'a.value')
        self.assertEqual(by_node['sum']['writes']['value'], 'i32')
        self.assertEqual(by_node['sum']['wave'], 1)
        # embedded in graph view too
        view = build_graph_view(graph)
        self.assertEqual(view['inspection']['steps'][-1]['source_node'], 'sum')

    def test_cli_real_path_emits_graph_view_and_inspection(self):
        module = {
            'format': 'nova.ir/0.1',
            'module': 'demo',
            'graphs': [{
                'name': 'main',
                'nodes': [
                    {'id': 'a', 'op': 'core.const', 'args': {'value': 1}, 'outputs': {'value': 'i32'}},
                    {'id': 'b', 'op': 'core.const', 'args': {'value': 2}, 'outputs': {'value': 'i32'}},
                    {'id': 'sum', 'op': 'core.i32.add.checked', 'inputs': {'left': 'a.value', 'right': 'b.value'}, 'outputs': {'value': 'i32'}},
                ],
            }],
        }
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
            # inspect mode
            proc2 = subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_graph.py'), str(mod), '--graph', 'main', '--inspect'],
                                   capture_output=True, text=True, env=env)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            insp = json.loads(proc2.stdout)
            self.assertEqual(insp['format'], 'nova.source-machine-inspection/0.1')
            self.assertEqual(insp['steps'][2]['source_node'], 'sum')


if __name__ == '__main__':
    unittest.main()