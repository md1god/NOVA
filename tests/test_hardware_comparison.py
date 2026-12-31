import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HardwareComparisonTests(unittest.TestCase):
    def test_comparison_doc_exists_and_has_required_sections(self):
        doc = (ROOT / 'benchmarks/hardware-comparison/COMPARISON.md').read_text(encoding='utf-8')
        for needle in [
            '# U17-4',
            '## Sources',
            '## Method',
            '## Result',
            '## Limits',
            'not a measured',
            'Hennessy',
            'Agner Fog',
            'U17-3',
            'U17-1',
        ]:
            self.assertIn(needle, doc)

    def test_comparison_mentions_both_sides(self):
        doc = (ROOT / 'benchmarks/hardware-comparison/COMPARISON.md').read_text(encoding='utf-8')
        self.assertIn('NOVA analytic model', doc)
        self.assertIn('Reference scalar CPU class', doc)
        self.assertIn('No claim of superiority', doc)


if __name__ == '__main__':
    unittest.main()
