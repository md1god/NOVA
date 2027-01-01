import threading, time, unittest
from nova.concurrency import AtomicInt, Channel, TaskGroup, run_async, gather_async

class ConcurrencyTests(unittest.TestCase):
    def test_atomic_int(self):
        a = AtomicInt(0)
        threads = [threading.Thread(target=lambda: [a.add(1) for _ in range(1000)]) for _ in range(4)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(a.get(), 4000)
        self.assertTrue(a.compare_and_swap(4000, 99))
        self.assertFalse(a.compare_and_swap(4000, 1))
        self.assertEqual(a.get(), 99)

    def test_channel_send_recv(self):
        ch: Channel[int] = Channel(maxsize=1)
        out = []
        def worker():
            out.append(ch.recv(timeout=1))
        t = threading.Thread(target=worker)
        t.start()
        ch.send(42, timeout=1)
        t.join(timeout=1)
        self.assertEqual(out, [42])

    def test_channel_close_flag(self):
        ch = Channel()
        self.assertFalse(ch.closed)
        ch.close()
        self.assertTrue(ch.closed)
        with self.assertRaises(RuntimeError):
            ch.send(1)

    def test_task_group(self):
        a = AtomicInt(0)
        tg = TaskGroup()
        for _ in range(5):
            tg.start(lambda: a.add(1))
        tg.join(timeout=1)
        self.assertEqual(a.get(), 5)

    def test_task_group_timeout_does_not_report_success(self):
        tg = TaskGroup()
        tg.start(lambda: time.sleep(0.2))
        with self.assertRaises(TimeoutError):
            tg.join(timeout=0.01)
        # allow cleanup
        tg.join(timeout=1)

    def test_task_group_propagates_errors(self):
        tg = TaskGroup()
        def boom():
            raise ValueError('boom')
        tg.start(boom)
        with self.assertRaises(RuntimeError):
            tg.join(timeout=1)

    def test_task_group_concurrent_start(self):
        a = AtomicInt(0)
        tg = TaskGroup()
        threads = [threading.Thread(target=lambda: tg.start(lambda: a.add(1))) for _ in range(10)]
        for t in threads: t.start()
        for t in threads: t.join()
        tg.join(timeout=1)
        self.assertEqual(a.get(), 10)

    def test_async_run_and_gather(self):
        async def f(x):
            return x + 1
        self.assertEqual(run_async(f(1)), 2)
        async def main():
            return await gather_async(f(1), f(2), f(3))
        self.assertEqual(run_async(main()), [2,3,4])

    def test_async_failure_propagates(self):
        async def boom():
            raise ValueError('boom')
        with self.assertRaises(ValueError):
            run_async(boom())
        async def main():
            return await gather_async(boom())
        with self.assertRaises(ValueError):
            run_async(main())

    def test_async_cancellation(self):
        import asyncio
        async def slow():
            await asyncio.sleep(10)
        async def main():
            task = asyncio.create_task(slow())
            await asyncio.sleep(0)
            task.cancel()
            await task
        with self.assertRaises(asyncio.CancelledError):
            run_async(main())

if __name__ == '__main__':
    unittest.main()
