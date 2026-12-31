import unittest

from nova.runtime import CancelToken, CancelledError, TaskGroup, run_with_cleanup


class RuntimeContractsTests(unittest.TestCase):
    def test_cancel_token(self):
        t = CancelToken()
        t.cancel('stop')
        with self.assertRaises(CancelledError):
            t.check()

    def test_cleanup_runs_on_error(self):
        seen = {}
        def step():
            raise ValueError('boom')
        def cleanup(err):
            seen['err'] = str(err)
        with self.assertRaises(ValueError):
            run_with_cleanup(step, cleanup)
        self.assertEqual(seen['err'], 'boom')

    def test_cleanup_runs_on_success(self):
        seen = {'ok': False}
        def step():
            return 1
        def cleanup(err):
            seen['ok'] = err is None
        self.assertEqual(run_with_cleanup(step, cleanup), 1)
        self.assertTrue(seen['ok'])

    def test_task_group_runs_in_order(self):
        g = TaskGroup()
        g.add('a', lambda: 1)
        g.add('b', lambda: 2)
        self.assertEqual(g.run_all(), [('a',1), ('b',2)])

    def test_task_group_cancel_stops_before_next(self):
        g = TaskGroup()
        g.add('a', lambda: 1)
        g.cancel('stop')
        with self.assertRaises(CancelledError):
            g.run_all()


if __name__ == '__main__':
    unittest.main()
