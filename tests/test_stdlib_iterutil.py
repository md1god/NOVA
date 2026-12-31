import unittest

from nova.stdlib.iterutil import chunked, windowed


class IterutilTests(unittest.TestCase):
    def test_chunked(self):
        self.assertEqual(chunked([1,2,3,4,5],2), [[1,2],[3,4],[5]])
        with self.assertRaises(ValueError):
            chunked([1],0)

    def test_windowed(self):
        self.assertEqual(windowed([1,2,3,4],2), [[1,2],[2,3],[3,4]])
        self.assertEqual(windowed([1],2), [])


if __name__ == '__main__':
    unittest.main()
