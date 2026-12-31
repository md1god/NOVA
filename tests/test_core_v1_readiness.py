import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CoreV1ReadinessGateTests(unittest.TestCase):
    def test_readiness_doc_exists_and_has_required_sections(self):
        doc = (ROOT / 'docs/CORE-V1-READINESS.md').read_text(encoding='utf-8')
        for needle in [
            '# Core v1 readiness gate (U1-5)',
            'two independent implementations agree',
            '## Required evidence',
            '## Gate decision',
            'NOT READY TO FREEZE',
            'Cross-implementation agreement record',
            'docs/CORE-V1-SEMANTIC-DESIGN.md',
        ]:
            self.assertIn(needle, doc)

    def test_gate_is_not_declared_frozen_without_agreement(self):
        doc = (ROOT / 'docs/CORE-V1-READINESS.md').read_text(encoding='utf-8')
        self.assertIn('not met', doc.lower())
        self.assertNotIn('STATUS: FROZEN', doc)
        self.assertNotIn('FROZEN: YES', doc)

    def test_referenced_evidence_paths_exist(self):
        for rel in ['docs/CORE-V1-SEMANTIC-DESIGN.md', 'docs/CORE-V1-DECISION-QUEUE.md', 'tests/test_conformance_suite.py', 'src/nova/core.py']:
            self.assertTrue((ROOT / rel).exists(), rel)


if __name__ == '__main__':
    unittest.main()
