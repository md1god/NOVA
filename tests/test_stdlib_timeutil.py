import unittest

from nova.stdlib.timeutil import parse_duration_ms, format_duration_ms


class TimeutilTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_duration_ms('1500ms'), 1500)
        self.assertEqual(parse_duration_ms('2s'), 2000)
        self.assertEqual(parse_duration_ms('3m'), 180000)
        self.assertEqual(parse_duration_ms('1h'), 3600000)

    def test_format(self):
        self.assertEqual(format_duration_ms(0), '0ms')
        self.assertEqual(format_duration_ms(2000), '2s')
        self.assertEqual(format_duration_ms(1500), '1500ms')

    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_duration_ms('2x')
        with self.assertRaises(ValueError):
            format_duration_ms(-1)


if __name__ == '__main__':
    unittest.main()
