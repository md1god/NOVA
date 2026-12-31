import threading, time, unittest
from nova.concurrency import AtomicInt, Channel, TaskGroup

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

if __name__ == '__main__':
    unittest.main()
