import os
import socket
import tempfile
import unittest
from pathlib import Path

from nova.core import Capability, NovaError, execute_module
from nova.resource_scope import ResourceScope, atomic_write
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

EXECUTORS = (execute_module, execute_module_compiled)

FAILS_AFTER_EFFECT = """
graph g {
  capability out: Trace.Write
  input v: f64[]
  one: i32 = const 1
  zero: i32 = const 0
  t: i32 = core.i32.trace(value: one) using out
  bad: i32 = core.i32.div.checked(left: t, right: zero)
  out r = bad
}
"""


class Closeable:
    def __init__(self, log, name, fail=0):
        self.log, self.name, self.fail = log, name, fail

    def close(self):
        self.log.append(self.name)
        if self.fail:
            self.fail -= 1
            raise OSError(self.name)


class ResourceScopeTests(unittest.TestCase):
    def test_releases_in_reverse_order_and_only_once(self):
        log = []
        with ResourceScope() as scope:
            scope.own(Closeable(log, "a"))
            scope.own(Closeable(log, "b"))
        scope.close()
        self.assertEqual(log, ["b", "a"])

    def test_closes_real_files_sockets_and_buffers(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "d.bin")
            path.write_bytes(b"abc")
            left, right = socket.socketpair()
            with ResourceScope() as scope:
                handle = scope.open_file(path)
                scope.own(left)
                scope.own(right)
                buffer = scope.buffer(4)
                buffer.data[:] = b"abcd"
                view = buffer.data
                self.assertEqual(handle.read(), b"abc")
            self.assertTrue(handle.closed)
            self.assertEqual((left.fileno(), right.fileno()), (-1, -1))
            self.assertTrue(buffer.released)
            self.assertEqual(bytes(view), b"\0\0\0\0")

    def test_the_body_error_wins_and_every_resource_is_attempted(self):
        log = []
        with self.assertRaises(ValueError):
            with ResourceScope() as scope:
                scope.own(Closeable(log, "a"))
                scope.own(Closeable(log, "b", fail=1))
                raise ValueError("body")
        self.assertEqual(log, ["b", "a"])
        self.assertEqual([str(e) for e in scope.errors], ["b"])
        scope.close()  # only the failed release is retried
        self.assertEqual(log, ["b", "a", "b"])

    def test_a_cleanup_error_surfaces_when_the_body_succeeded(self):
        with self.assertRaises(OSError):
            with ResourceScope() as scope:
                scope.own(Closeable([], "a", fail=1))

    def test_a_closed_scope_refuses_and_releases_new_resources(self):
        log = []
        scope = ResourceScope()
        scope.close()
        with self.assertRaises(NovaError):
            scope.own(Closeable(log, "late"))
        self.assertEqual(log, ["late"])

    def test_rejects_resources_without_cleanup_and_bad_sizes(self):
        with ResourceScope() as scope:
            with self.assertRaises(NovaError):
                scope.own(object())
            for size in (-1, True, 2**40):
                with self.assertRaises(NovaError):
                    scope.buffer(size)

    def test_keyboard_interrupt_still_releases(self):
        log = []
        with self.assertRaises(KeyboardInterrupt):
            with ResourceScope() as scope:
                scope.own(Closeable(log, "a"))
                raise KeyboardInterrupt
        self.assertEqual(log, ["a"])

    def test_scoped_capability_is_revoked_after_cancellation(self):
        module = parse_text(FAILS_AFTER_EFFECT)
        for run in EXECUTORS:
            with self.subTest(run=run.__name__):
                with self.assertRaises(NovaError):
                    with ResourceScope() as scope:
                        cap = scope.own(Capability("Trace.Write", [].append))
                        run(module, capabilities={"out": cap}, inputs={"v": [1.0]}, cancelled=lambda: True)
                self.assertTrue(cap.closed and cap.revoked)


class ValueReleaseTests(unittest.TestCase):
    """A failed or cancelled run must not keep its values alive through the traceback."""

    def _retained(self, error):
        found, tb = [], error.__traceback__
        while tb is not None:
            code = tb.tb_frame.f_code
            if code.co_name == "_execute_module_impl" or code.co_filename.startswith("<nova:"):
                found.extend(tb.tb_frame.f_locals)
            tb = tb.tb_next
        return found

    def test_error_and_cancellation_release_intermediate_values(self):
        module = parse_text(FAILS_AFTER_EFFECT)
        for run in EXECUTORS:
            for cancelled in (None, lambda it=iter([False] * 3 + [True] * 9): next(it)):
                with self.subTest(run=run.__name__, cancelled=bool(cancelled)):
                    try:
                        run(module, capabilities={"out": Capability("Trace.Write")},
                            inputs={"v": [1.0] * 1000}, cancelled=cancelled)
                    except NovaError as error:
                        self.assertEqual(self._retained(error), [])
                    else:
                        self.fail("expected NovaError")


class PartialEffectTests(unittest.TestCase):
    def test_failure_reports_effects_already_performed(self):
        module = parse_text(FAILS_AFTER_EFFECT)
        for run in EXECUTORS:
            with self.subTest(run=run.__name__):
                seen = []
                with self.assertRaises(NovaError) as caught:
                    run(module, capabilities={"out": Capability("Trace.Write", seen.append)}, inputs={"v": []})
                self.assertEqual(seen, [1])
                self.assertEqual(caught.exception.effects_performed, (("t", "core.i32.trace"),))

    def test_cancellation_before_the_effect_reports_none(self):
        module = parse_text(FAILS_AFTER_EFFECT)
        for run in EXECUTORS:
            with self.subTest(run=run.__name__):
                with self.assertRaises(NovaError) as caught:
                    run(module, capabilities={"out": Capability("Trace.Write")}, inputs={"v": []},
                        cancelled=lambda: True)
                self.assertEqual(caught.exception.effects_performed, ())


class AtomicWriteTests(unittest.TestCase):
    def test_interrupted_write_keeps_the_old_file_and_no_temporary(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "receipt.json")
            atomic_write(path, b"old")

            def chunks():
                yield b"new"
                raise KeyboardInterrupt

            with self.assertRaises(KeyboardInterrupt):
                atomic_write(path, chunks())
            self.assertEqual(path.read_bytes(), b"old")
            self.assertEqual(os.listdir(root), ["receipt.json"])


if __name__ == "__main__":
    unittest.main()
