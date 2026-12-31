import asyncio
import threading
import time
import unittest

from nova.concurrency import (
    INT64_MAX,
    INT64_MIN,
    MAX_CHANNEL_CAPACITY,
    AtomicInt,
    CancellationToken,
    Channel,
    ChannelClosedError,
    Mutex,
    Scope,
    Semaphore,
    contract_summary,
    gather_ordered,
    run_async,
)
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.lifetime import AtomicOrdering


class ContractSummaryTests(unittest.TestCase):
    def test_summary_describes_bounded_host_layer(self):
        summary = contract_summary()
        self.assertEqual(summary["format"], "nova.concurrency-contract/0.1")
        self.assertEqual(summary["channel"]["max_capacity"], MAX_CHANNEL_CAPACITY)
        self.assertTrue(summary["channel"]["bounded"])
        self.assertTrue(summary["channel"]["close_drains_buffer"])
        self.assertEqual(summary["atomics"]["min"], INT64_MIN)
        self.assertEqual(summary["atomics"]["max"], INT64_MAX)
        self.assertIn("relaxed", summary["atomics"]["orderings"])
        self.assertTrue(any("cooperative" in item for item in summary["limits"]))


class AtomicIntTests(unittest.TestCase):
    def test_construction_validates_types_and_bounds(self):
        with self.assertRaises(NovaError):
            AtomicInt(True)
        with self.assertRaises(NovaError):
            AtomicInt(5, min_value=10, max_value=1)
        with self.assertRaises(NovaError):
            AtomicInt(11, min_value=0, max_value=10)
        with self.assertRaises(NovaError):
            AtomicInt(1, min_value=0.0, max_value=10)
        atom = AtomicInt(3, min_value=-5, max_value=5)
        self.assertEqual(atom.load(), 3)
        self.assertEqual(atom.bounds, (-5, 5))

    def test_load_store_exchange_and_cas(self):
        atom = AtomicInt(10)
        self.assertEqual(atom.load(AtomicOrdering.ACQUIRE), 10)
        atom.store(20, AtomicOrdering.RELEASE)
        self.assertEqual(atom.load(AtomicOrdering.SEQ_CST), 20)
        self.assertEqual(atom.exchange(30, AtomicOrdering.ACQ_REL), 20)
        self.assertEqual(atom.compare_and_swap(31, 40), (False, 30))
        self.assertEqual(atom.load(), 30)
        self.assertEqual(atom.compare_and_swap(30, 40), (True, 30))
        self.assertEqual(atom.load(), 40)
        with self.assertRaises(NovaError):
            atom.store(True)
        with self.assertRaises(NovaError):
            atom.exchange(2.5)

    def test_ordering_rules_match_memory_contract_subset(self):
        atom = AtomicInt(0)
        with self.assertRaises(NovaError):
            atom.load(AtomicOrdering.RELEASE)
        with self.assertRaises(NovaError):
            atom.store(1, AtomicOrdering.ACQUIRE)
        with self.assertRaises(NovaError):
            atom.fetch_add(1, "seq_cst")
        self.assertEqual(atom.load(AtomicOrdering.RELAXED), 0)

    def test_fetch_add_overflow_fails_closed_without_mutation(self):
        atom = AtomicInt(INT64_MAX)
        with self.assertRaises(NovaError) as ctx:
            atom.fetch_add(1)
        self.assertEqual(ctx.exception.code, ErrorCode.OVERFLOW)
        self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)
        self.assertEqual(atom.load(), INT64_MAX)
        atom = AtomicInt(INT64_MIN)
        with self.assertRaises(NovaError) as ctx:
            atom.fetch_add(-1)
        self.assertEqual(ctx.exception.code, ErrorCode.OVERFLOW)
        self.assertEqual(atom.load(), INT64_MIN)

    def test_concurrent_fetch_add_is_atomic(self):
        atom = AtomicInt(0)
        threads = [
            threading.Thread(target=lambda: [atom.fetch_add(1) for _ in range(500)])
            for _ in range(8)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(atom.load(), 4000)


class CancellationTokenTests(unittest.TestCase):
    def test_cancel_is_idempotent_and_cascades_to_children(self):
        parent = CancellationToken()
        child = parent.derive()
        grandchild = child.derive()
        self.assertFalse(parent.is_cancelled())
        parent.cancel("stop")
        self.assertTrue(parent.is_cancelled())
        self.assertTrue(child.is_cancelled())
        self.assertTrue(grandchild.is_cancelled())
        self.assertEqual(child.reason, "stop")
        self.assertEqual(grandchild.reason, "stop")
        parent.cancel("second")
        self.assertEqual(parent.reason, "stop")

    def test_derived_token_from_cancelled_parent_is_already_cancelled(self):
        parent = CancellationToken()
        parent.cancel("already")
        child = parent.derive()
        self.assertTrue(child.is_cancelled())
        with self.assertRaises(NovaError) as ctx:
            child.check()
        self.assertEqual(ctx.exception.code, ErrorCode.CANCELLED)
        self.assertEqual(ctx.exception.category, ErrorCategory.CANCELLATION)
        self.assertEqual(ctx.exception.payload["reason"], "already")

    def test_wait_and_context_exit_cancels(self):
        token = CancellationToken()
        self.assertFalse(token.wait(0.01))
        token.cancel()
        self.assertTrue(token.wait(0.01))
        with self.assertRaises(ValueError):
            with CancellationToken() as scoped:
                raise ValueError("boom")
        self.assertTrue(scoped.is_cancelled())
        with self.assertRaises(NovaError):
            CancellationToken().cancel(4)


class MutexTests(unittest.TestCase):
    def test_mutex_excludes_and_tracks_owner(self):
        mutex = Mutex()
        self.assertFalse(mutex.locked())
        self.assertTrue(mutex.acquire(blocking=False))
        self.assertTrue(mutex.locked())
        self.assertFalse(mutex.acquire(blocking=False))
        mutex.release()
        self.assertFalse(mutex.locked())
        with self.assertRaises(NovaError) as ctx:
            mutex.release()
        self.assertEqual(ctx.exception.code, ErrorCode.PRECONDITION_FAILED)
        with mutex:
            self.assertTrue(mutex.locked())
        self.assertFalse(mutex.locked())

    def test_release_from_non_owner_fails_closed(self):
        mutex = Mutex()
        acquired = threading.Event()
        release = threading.Event()
        outcome = {}

        def holder():
            mutex.acquire()
            acquired.set()
            release.wait(2)
            mutex.release()

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(acquired.wait(2))
        with self.assertRaises(NovaError) as ctx:
            mutex.release()
        outcome["code"] = ctx.exception.code
        release.set()
        thread.join(2)
        self.assertEqual(outcome["code"], ErrorCode.PRECONDITION_FAILED)
        self.assertFalse(mutex.locked())

    def test_timeout_and_cancelled_acquire(self):
        mutex = Mutex()
        mutex.acquire()
        self.assertFalse(mutex.acquire(timeout=0.01))
        token = CancellationToken()
        token.cancel()
        with self.assertRaises(NovaError):
            mutex.acquire(token=token)
        mutex.release()
        with self.assertRaises(NovaError):
            mutex.acquire(timeout=-1)
        with self.assertRaises(NovaError):
            mutex.acquire(blocking=False, timeout=0.1)


class SemaphoreTests(unittest.TestCase):
    def test_counting_and_over_release(self):
        semaphore = Semaphore(2)
        self.assertEqual(semaphore.available, 2)
        self.assertTrue(semaphore.acquire())
        self.assertEqual(semaphore.available, 1)
        self.assertTrue(semaphore.acquire(1))
        self.assertEqual(semaphore.available, 0)
        semaphore.release()
        self.assertEqual(semaphore.available, 1)
        with self.assertRaises(NovaError):
            semaphore.release(5)
        with self.assertRaises(NovaError):
            semaphore.acquire(0)
        with self.assertRaises(NovaError):
            semaphore.acquire(3)
        with self.assertRaises(NovaError):
            Semaphore(True)

    def test_timeout_cancel_and_context_manager(self):
        semaphore = Semaphore(1)
        with semaphore:
            self.assertEqual(semaphore.available, 0)
            self.assertFalse(semaphore.acquire(timeout=0.01))
            token = CancellationToken()
            token.cancel()
            with self.assertRaises(NovaError):
                semaphore.acquire(token=token)
        self.assertEqual(semaphore.available, 1)
        with self.assertRaises(NovaError):
            Semaphore(0).acquire(1)

    def test_blocked_acquire_is_woken_by_release(self):
        semaphore = Semaphore(1)
        semaphore.acquire()
        result = {}

        def waiter():
            result["acquired"] = semaphore.acquire(timeout=2)

        thread = threading.Thread(target=waiter)
        thread.start()
        time.sleep(0.05)
        semaphore.release()
        thread.join(2)
        self.assertTrue(result.get("acquired"))
        self.assertEqual(semaphore.available, 0)


class ChannelTests(unittest.TestCase):
    def test_capacity_and_fifo_order(self):
        with self.assertRaises(NovaError):
            Channel(0)
        with self.assertRaises(NovaError):
            Channel(MAX_CHANNEL_CAPACITY + 1)
        with self.assertRaises(NovaError):
            Channel(True)
        channel = Channel(3)
        self.assertTrue(channel.try_send("a"))
        self.assertTrue(channel.try_send("b"))
        self.assertTrue(channel.send("c"))
        self.assertEqual(len(channel), 3)
        self.assertFalse(channel.try_send("d"))
        self.assertEqual(channel.recv(), "a")
        self.assertEqual(channel.recv(), "b")
        self.assertEqual(channel.recv(), "c")
        self.assertEqual(channel.try_recv(), (False, None))

    def test_close_drains_buffer_then_fails_closed(self):
        channel = Channel(2)
        channel.send(1)
        channel.send(2)
        channel.close()
        channel.close()
        self.assertTrue(channel.closed)
        self.assertEqual(channel.recv(), 1)
        self.assertEqual(channel.recv(), 2)
        with self.assertRaises(ChannelClosedError):
            channel.recv()
        with self.assertRaises(ChannelClosedError):
            channel.send(3)
        with self.assertRaises(ChannelClosedError):
            channel.try_send(3)
        self.assertIsInstance(ChannelClosedError(), NovaError)

    def test_timeouts_and_cancellation(self):
        channel = Channel(1)
        self.assertTrue(channel.send(1, timeout=0.01))
        self.assertFalse(channel.send(2, timeout=0.01))
        with self.assertRaises(TimeoutError):
            Channel(1).recv(timeout=0.01)
        token = CancellationToken()
        token.cancel()
        with self.assertRaises(NovaError):
            Channel(1).send(1, token=token)
        with self.assertRaises(NovaError):
            Channel(1).recv(token=token)

    def test_blocking_send_and_recv_wake_each_other(self):
        channel = Channel(1)
        channel.send("first")
        sent = {}

        def sender():
            sent["ok"] = channel.send("second", timeout=2)

        thread = threading.Thread(target=sender)
        thread.start()
        time.sleep(0.05)
        self.assertEqual(channel.recv(), "first")
        thread.join(2)
        self.assertTrue(sent.get("ok"))
        self.assertEqual(channel.recv(), "second")

        received = {}

        def receiver():
            received["value"] = channel.recv(timeout=2)

        thread = threading.Thread(target=receiver)
        thread.start()
        time.sleep(0.05)
        self.assertTrue(channel.send("third"))
        thread.join(2)
        self.assertEqual(received.get("value"), "third")

    def test_concurrent_producer_consumer_preserves_all_items(self):
        channel = Channel(4)
        total = 200
        consumed = []
        lock = threading.Lock()

        def producer():
            for index in range(total):
                channel.send(index)

        def consumer():
            for _ in range(total):
                value = channel.recv(timeout=5)
                with lock:
                    consumed.append(value)

        threads = [threading.Thread(target=producer), threading.Thread(target=consumer)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(consumed, list(range(total)))
        self.assertEqual(len(channel), 0)


class ScopeTests(unittest.TestCase):
    def test_scope_joins_all_tasks_and_collects_results(self):
        results = {}
        with Scope(name="demo") as scope:
            def work(key, value):
                time.sleep(0.02)
                results[key] = value
                return value * 2

            first = scope.spawn(work, "a", 2, name="first")
            second = scope.spawn(work, "b", 3, name="second")
            self.assertEqual(len(scope.tasks), 2)
        self.assertEqual(results, {"a": 2, "b": 3})
        self.assertEqual(first.result, 4)
        self.assertEqual(second.result, 6)
        self.assertTrue(first.done and second.done)

    def test_spawn_outside_scope_and_validation(self):
        scope = Scope()
        with self.assertRaises(NovaError):
            scope.spawn(lambda: None)
        with self.assertRaises(NovaError):
            Scope(name="")
        with self.assertRaises(NovaError):
            Scope(max_tasks=0)
        with self.assertRaises(NovaError):
            Scope(parent="bad")
        with Scope() as active:
            with self.assertRaises(NovaError):
                active.spawn("not-callable")
            active.spawn(lambda: None, name="named")
            with self.assertRaises(NovaError):
                active.spawn(lambda: None, name="named")
        with self.assertRaises(NovaError):
            active.spawn(lambda: None)
        with self.assertRaises(NovaError):
            active.__enter__()
        with self.assertRaises(NovaError):
            with Scope(max_tasks=1) as limited:
                limited.spawn(lambda: None)
                limited.spawn(lambda: None)

    def test_task_failure_cancels_sibling_and_propagates_root_error(self):
        sibling_saw_cancel = {}
        with self.assertRaises(ValueError) as ctx:
            with Scope(name="fail") as scope:
                def failing():
                    time.sleep(0.05)
                    raise ValueError("boom")

                def waiting():
                    try:
                        scope.token.wait(2)
                        scope.check()
                        sibling_saw_cancel["value"] = "not-cancelled"
                    except NovaError as exc:
                        sibling_saw_cancel["value"] = exc.code

                # Spawn the waiter first so the root-cause preference is tested:
                # the first error in spawn order is the sibling's CANCELLED error.
                scope.spawn(waiting, name="waiter")
                scope.spawn(failing, name="failing")
        self.assertIsInstance(ctx.exception, ValueError)
        self.assertEqual(str(ctx.exception), "boom")
        self.assertEqual(sibling_saw_cancel.get("value"), ErrorCode.CANCELLED)

    def test_body_exception_cancels_and_joins_tasks(self):
        observed = {}
        with self.assertRaises(KeyError):
            with Scope(name="body") as scope:
                def waiter():
                    try:
                        scope.token.wait(2)
                        scope.check()
                    except NovaError as exc:
                        observed["code"] = exc.code

                scope.spawn(waiter)
                raise KeyError("body-failed")
        self.assertEqual(observed.get("code"), ErrorCode.CANCELLED)

    def test_cancelled_parent_prevents_scope_entry(self):
        parent = CancellationToken()
        parent.cancel("parent")
        with self.assertRaises(NovaError) as ctx:
            with Scope(parent=parent):
                pass
        self.assertEqual(ctx.exception.code, ErrorCode.CANCELLED)

    def test_join_timeout_and_result_before_done(self):
        release = threading.Event()
        with Scope() as scope:
            handle = scope.spawn(release.wait, 1, name="blocked")
            self.assertFalse(scope.join(timeout=0.01))
            with self.assertRaises(NovaError):
                _ = handle.result
            release.set()
            self.assertTrue(scope.join(timeout=2))
            self.assertTrue(handle.result)


class AsyncHelperTests(unittest.TestCase):
    def test_run_async_and_gather_ordered_preserve_order(self):
        async def value(number):
            return number * 10

        async def main():
            return await gather_ordered([value(1), value(2), value(3)])

        self.assertEqual(run_async(main()), [10, 20, 30])

    def test_gather_ordered_cancels_siblings_on_failure(self):
        cancelled = {}

        async def ok():
            await asyncio.sleep(0.05)
            return "ok"

        async def bad():
            await asyncio.sleep(0.01)
            raise RuntimeError("bad")

        async def run():
            try:
                await gather_ordered([ok(), bad()])
            except RuntimeError as exc:
                cancelled["message"] = str(exc)

        run_async(run())
        self.assertEqual(cancelled.get("message"), "bad")


if __name__ == "__main__":
    unittest.main()

