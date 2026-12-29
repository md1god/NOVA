import copy
import unittest

from nova.core import NovaError, execute_module
from nova.receipt import make_receipt
from nova.text import parse_text


class LifetimeBehaviorTests(unittest.TestCase):
    def test_capability_close_releases_handler_resource_and_revokes(self):
        from nova.core import Capability

        events = []

        class Handle:
            def close(self):
                events.append("closed")

        cap = Capability("Trace.Write", handler=Handle())
        self.assertFalse(cap.revoked)
        cap.close()
        self.assertEqual(events, ["closed"])
        self.assertTrue(cap.closed)
        self.assertTrue(cap.revoked)
        # idempotent
        cap.close()
        self.assertEqual(events, ["closed"])

    def test_release_capabilities_deterministic_and_continues_on_error(self):
        from nova.core import Capability, release_capabilities

        events = []

        class Bad:
            def close(self):
                events.append("bad")
                raise RuntimeError("boom")

        class Good:
            def close(self):
                events.append("good")

        caps = {"b": Capability("B.Y", handler=Good()), "a": Capability("A.X", handler=Bad())}
        with self.assertRaises(RuntimeError):
            release_capabilities(caps)
        # both attempted; deterministic order by capability name
        self.assertEqual(events, ["bad", "good"])
        self.assertTrue(caps["a"].revoked)   # refuses new effects
        self.assertFalse(caps["a"].closed)   # but the failed release can be retried
        self.assertTrue(caps["b"].closed)
        self.assertTrue(caps["a"].revoked)
        self.assertTrue(caps["b"].revoked)

    def test_cancellation_fails_closed_before_effect_and_allows_cleanup(self):
        from nova.core import Capability, release_capabilities

        events = []
        module = parse_text(
            """
graph g {
  capability log: Trace.Write
  a: i32 = const 1
  t: i32 = core.i32.trace(value: a) using log
  out t = t
}
"""
        )
        cap = Capability("Trace.Write", handler=lambda v: events.append(("trace", v)))
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, None, {"log": cap}, cancelled=lambda: True)
        self.assertEqual(ctx.exception.code, "nova.cancellation.cancelled")
        self.assertEqual(events, [])  # no effect ran
        release_capabilities({"log": cap})
        self.assertTrue(cap.closed)
        with self.assertRaises(NovaError):
            # closed/revoked capability fails closed
            execute_module(module, None, {"log": cap})

    def test_runtime_error_does_not_rollback_prior_effect_but_cleanup_possible(self):
        from nova.core import Capability, release_capabilities

        seen = []

        class Handler:
            def __call__(self, value):
                seen.append(value)
                if len(seen) == 2:
                    raise RuntimeError("host trace handler failed")

            def close(self):
                seen.append("closed")

        module = parse_text(
            """
graph g {
  capability log: Trace.Write
  value: i32 = const 1
  first: i32 = core.i32.trace(value: value) using log
  second: i32 = core.i32.trace(value: first) using log
  out result = second
}
"""
        )
        cap = Capability("Trace.Write", handler=Handler())
        with self.assertRaisesRegex(RuntimeError, "host trace handler failed"):
            execute_module(module, None, {"log": cap})
        # prior effect observed, no rollback
        self.assertEqual(seen, [1, 1])
        release_capabilities({"log": cap})
        self.assertEqual(seen, [1, 1, "closed"])

    def test_capability_context_manager_releases_on_exit(self):
        from nova.core import Capability

        events = []

        class Handle:
            def close(self):
                events.append("closed")

        with Capability("Trace.Write", handler=Handle()) as cap:
            self.assertFalse(cap.closed)
        self.assertEqual(events, ["closed"])
        self.assertTrue(cap.closed)
        self.assertTrue(cap.revoked)

    def test_auto_release_cleans_up_external_resource_on_success(self):
        from nova.core import Capability

        events = []

        class ExternalResource:
            def __call__(self, value):
                events.append(("write", value))

            def close(self):
                events.append("closed")

        module = parse_text(
            """
graph g {
  capability log: Trace.Write
  value: i32 = const 7
  traced: i32 = core.i32.trace(value: value) using log
  out result = traced
}
"""
        )
        cap = Capability("Trace.Write", handler=ExternalResource())
        result = execute_module(
            module, None, {"log": cap}, auto_release_capabilities=True
        )
        self.assertEqual(result, {"result": 7})
        self.assertEqual(events, [("write", 7), "closed"])
        self.assertTrue(cap.closed)
        self.assertTrue(cap.revoked)

    def test_auto_release_cleans_up_on_cancellation(self):
        from nova.core import Capability

        events = []
        module = parse_text(
            "\n".join([
                "graph g {",
                "  capability log: Trace.Write",
                "  a: i32 = const 1",
                "  t: i32 = core.i32.trace(value: a) using log",
                "  out t = t",
                "}",
            ])
        )
        cap = Capability("Trace.Write", handler=lambda v: events.append(("trace", v)))
        with self.assertRaises(NovaError) as ctx:
            execute_module(module, None, {"log": cap}, cancelled=lambda: True, auto_release_capabilities=True)
        self.assertEqual(ctx.exception.code, "nova.cancellation.cancelled")
        self.assertEqual(events, [])  # no effect ran
        self.assertTrue(cap.closed)
        self.assertTrue(cap.revoked)

    def test_auto_release_cleans_up_external_resource_handler_on_error(self):
        from nova.core import Capability

        events = []

        class ExternalResource:
            def __call__(self, value):
                events.append(("write", value))

            def close(self):
                events.append("closed")

        module = parse_text(
            "\n".join([
                "graph g {",
                "  capability log: Trace.Write",
                "  value: i32 = const 1",
                "  traced: i32 = core.i32.trace(value: value) using log",
                "  zero: i32 = const 0",
                "  boom: i32 = core.i32.div.checked(left: traced, right: zero)",
                "  out boom = boom",
                "}",
            ])
        )
        cap = Capability("Trace.Write", handler=ExternalResource())
        with self.assertRaises(NovaError):
            execute_module(module, None, {"log": cap}, auto_release_capabilities=True)
        # effect happened before error, then resource was deterministically closed
        self.assertEqual(events, [("write", 1), "closed"])
        self.assertTrue(cap.closed)

    def test_f64a_input_is_copied_and_caller_list_not_mutated(self):
        module = parse_text(
            """
graph g {
  input xs: f64[]
  out ys = xs
}
"""
        )
        xs = [1.0, 2.0, 3.0]
        result = execute_module(module, None, {}, {"xs": xs})

        # Exported result is a new list value, not the caller's mutable object.
        self.assertEqual(result["ys"], [1.0, 2.0, 3.0])
        self.assertIsNot(result["ys"], xs)

        # Mutating the caller's input after execution does not affect the result.
        xs.append(99.0)
        self.assertEqual(result["ys"], [1.0, 2.0, 3.0])

        # Mutating the exported result does not affect a fresh execution.
        result["ys"].append(42.0)
        again = execute_module(module, None, {}, {"xs": [1.0, 2.0, 3.0]})
        self.assertEqual(again["ys"], [1.0, 2.0, 3.0])

    def test_append_produces_new_array_value_without_mutating_original(self):
        module = parse_text(
            """
graph g {
  input xs: f64[]
  one: f64 = const 4.0
  ys: f64[] = core.f64a.append(array: xs, value: one)
  out original = xs
  out appended = ys
}
"""
        )
        result = execute_module(module, None, {}, {"xs": [1.0, 2.0, 3.0]})
        self.assertEqual(result["original"], [1.0, 2.0, 3.0])
        self.assertEqual(result["appended"], [1.0, 2.0, 3.0, 4.0])
        self.assertIsNot(result["original"], result["appended"])

    def test_runtime_error_fails_closed_without_partial_result(self):
        module = parse_text(
            """
graph g {
  a: i32 = const 1
  b: i32 = const 0
  q: i32 = core.i32.div.checked(left: a, right: b)
  out q = q
}
"""
        )
        with self.assertRaises(NovaError):
            execute_module(module)

    def test_budget_exhaustion_fails_closed_without_partial_result(self):
        module = parse_text(
            """
graph g {
  a: i32 = const 1
  b: i32 = const 2
  c: i32 = core.i32.add.checked(left: a, right: b)
  out c = c
}
"""
        )
        from nova.core import Budget

        with self.assertRaises(NovaError):
            execute_module(module, None, {}, {}, budget=Budget(max_steps=0))

    def test_make_receipt_does_not_mutate_caller_module_dict(self):
        module = parse_text(
            """
graph g {
  input x: i32
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out y = y
}
"""
        )
        before = copy.deepcopy(module)
        receipt = make_receipt(module, "g", {"x": 41})

        self.assertEqual(module, before)
        self.assertEqual(receipt["graph"], "g")
        self.assertEqual(receipt["result"], {"y": 42})


if __name__ == "__main__":
    unittest.main()
