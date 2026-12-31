import unittest
from pathlib import Path
from nova.text import parse_text
from nova.core import execute_module
ROOT = Path(__file__).resolve().parents[1]
class EmbeddedEmulatorTests(unittest.TestCase):
    def test_blink_example_runs(self):
        src=(ROOT/'examples/embedded/blink.nova').read_text(encoding='utf-8')
        mod=parse_text(src)
        res=execute_module(mod)
        self.assertEqual(res['led'],1)
if __name__=='__main__': unittest.main()
