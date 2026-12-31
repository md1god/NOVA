import unittest
from pathlib import Path

from nova.targets.freestanding import get_target, validate_target

ROOT = Path(__file__).resolve().parents[1]


class FreestandingTargetTests(unittest.TestCase):
    def test_descriptor(self):
        t = get_target()
        self.assertEqual(t['name'], 'nova-freestanding-x86_64')
        self.assertFalse(t['libc'])
        self.assertEqual(t['entry'], 'nova_entry')
        validate_target(t)

    def test_validate_rejects_bad(self):
        with self.assertRaises(ValueError):
            validate_target({'name':'x'})

    def test_scaffold_files_exist(self):
        self.assertTrue((ROOT / 'targets/freestanding/README.md').exists())
        self.assertTrue((ROOT / 'targets/freestanding/entry.c').exists())
        self.assertTrue((ROOT / 'targets/freestanding/link.ld').exists())


if __name__ == '__main__':
    unittest.main()
