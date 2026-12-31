import unittest

from nova.runtime import CancelToken, CancelledError, run_with_cleanup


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


if __name__ == '__main__':
    unittest.main()
