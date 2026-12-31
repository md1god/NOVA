import json
import unittest
from pathlib import Path

from nova.graph_view import build_graph_view, build_module_view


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


if __name__ == '__main__':
    unittest.main()
