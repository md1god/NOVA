import unittest
from pathlib import Path

from nova.text import parse_text
from nova.core import execute_module

ROOT = Path(__file__).resolve().parents[1]


class BootstrapStage2Tests(unittest.TestCase):
    def test_nova_subset_module_parses_and_runs(self):
        src = (ROOT / 'bootstrap/nova/core_subset.nova').read_text(encoding='utf-8')
        module = parse_text(src)
        result = execute_module(module)
        self.assertEqual(result['lit'], 7)
        self.assertEqual(result['add_zero'], 7)
        self.assertEqual(result['add'], 5)
        self.assertEqual(result['sub'], 6)
        self.assertEqual(result['mul'], 42)
        self.assertEqual(result['eq_true'], True)
        self.assertEqual(result['eq_false'], False)


if __name__ == '__main__':
    unittest.main()
