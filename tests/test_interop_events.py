import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ROOT / 'docs' / 'standards' / 'interop-events'
REQUIRED = {'id','date','type','surfaces','participants','fixtures','evidence','result','notes'}
TYPES = {'independent-implementation','interop-surface'}
RESULTS = {'pass','fail','partial'}

class InteropEventTests(unittest.TestCase):
    def test_events_exist_and_valid(self):
        files = sorted(EVENTS.glob('*.json'))
        self.assertTrue(files, 'at least one interop event record required')
        for p in files:
            obj = json.loads(p.read_text())
            self.assertEqual(set(obj.keys()), REQUIRED, p.name)
            self.assertTrue(obj['id'])
            self.assertRegex(obj['date'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertIn(obj['type'], TYPES)
            self.assertIn(obj['result'], RESULTS)
            for k in ('surfaces','participants','fixtures','evidence'):
                self.assertIsInstance(obj[k], list)
                self.assertTrue(obj[k], k)
            self.assertIsInstance(obj['notes'], str)

    def test_spec_mentions_events(self):
        spec = (ROOT / 'docs' / 'standards' / 'interop-events.md').read_text()
        for needle in ['Independent implementation check', 'Interop surface check', 'docs/standards/interop-events/']:
            self.assertIn(needle, spec)

if __name__ == '__main__':
    unittest.main()
