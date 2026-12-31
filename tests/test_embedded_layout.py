import json
import unittest
from pathlib import Path

from nova.targets.interrupts import InterruptVector, validate_table

ROOT = Path(__file__).resolve().parents[1]


class EmbeddedLayoutTests(unittest.TestCase):
    def test_layout_json(self):
        m = json.loads((ROOT / 'targets/embedded/layout.json').read_text())
        self.assertEqual(m['format'], 'nova.embedded-layout/0.1')
        self.assertEqual(m['entry'], 'nova_entry')
        names = [s['name'] for s in m['sections']]
        self.assertIn('.text', names)
        self.assertIn('.bss', names)

    def test_interrupt_table(self):
        t = [InterruptVector(0,'divide','isr_divide'), InterruptVector(13,'gpf','isr_gpf')]
        validate_table(t)
        with self.assertRaises(ValueError):
            validate_table([InterruptVector(1,'a','h'), InterruptVector(1,'b','h2')])


if __name__ == '__main__':
    unittest.main()
