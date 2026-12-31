import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FpgaPrototypeGateTests(unittest.TestCase):
    def test_gate_doc_exists_and_says_no_go(self):
        doc = (ROOT / 'hardware/fpga/README.md').read_text(encoding='utf-8')
        for needle in ['NO-GO', 'U17-1', 'U17-2', 'U17-3', 'U17-4', 'No FPGA/accelerator prototype', 'What would justify a prototype']:
            self.assertIn(needle, doc)

    def test_no_rtl_or_bitstream_claimed(self):
        doc = (ROOT / 'hardware/fpga/README.md').read_text(encoding='utf-8')
        self.assertIn('No RTL/bitstream/prototype exists', doc)


if __name__ == '__main__':
    unittest.main()
