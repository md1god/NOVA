import unittest

from nova.network import HttpRequest
from nova.async_runtime import DbQuery, TaskSpec


class AsyncNetworkContractsTests(unittest.TestCase):
    def test_http_request(self):
        HttpRequest('GET','https://example.com').validate()
        with self.assertRaises(ValueError):
            HttpRequest('FETCH','ftp://x').validate()

    def test_task_spec(self):
        TaskSpec('t').validate()
        with self.assertRaises(ValueError):
            TaskSpec('').validate()

    def test_db_query(self):
        DbQuery('select 1', (), True, 100).validate()
        with self.assertRaises(ValueError):
            DbQuery('', ()).validate()
        with self.assertRaises(ValueError):
            DbQuery('select 1', [], True, 100).validate()


if __name__ == '__main__':
    unittest.main()
