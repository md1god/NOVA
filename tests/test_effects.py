import unittest

from nova.core import Capability, NovaError, execute_module, validate_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

TRACED = """
graph g {
  capability log: Trace.Write
  a: i32 = const 19
  b: i32 = const 23
  sum: i32 = core.i32.add.checked(left: a, right: b)
  t1: i32 = core.i32.trace(value: sum) using log
  doubled: i32 = core.i32.add.checked(left: t1, right: t1)
  t2: i32 = core.i32.trace(value: doubled) using log
  out answer = t2
}
"""


class EffectTests(unittest.TestCase):
    def test_granted_capability_runs_and_effects_are_ordered(self):
        seen = []
        result = execute_module(parse_text(TRACED), None, {"log": Capability("Trace.Write", seen.append)})
        self.assertEqual(result, {"answer": 84})
        self.assertEqual(seen, [42, 84])

    def test_missing_grant_fails_closed(self):
        with self.assertRaises(NovaError):
            execute_module(parse_text(TRACED))
        with self.assertRaises(NovaError):
            execute_module(parse_text(TRACED), None, {})

    def test_wrong_authority_or_revoked_fails_closed(self):
        with self.assertRaises(NovaError):
            execute_module(parse_text(TRACED), None, {"log": Capability("Trace.Read")})
        with self.assertRaises(NovaError):
            execute_module(parse_text(TRACED), None, {"log": Capability("Trace.Write", revoked=True)})

    def test_revocation_during_run_is_enforced_at_effect_boundary(self):
        cap = Capability("Trace.Write")
        cap.handler = lambda value: setattr(cap, "revoked", True)
        with self.assertRaises(NovaError):
            execute_module(parse_text(TRACED), None, {"log": cap})

    def test_effectful_node_requires_declared_capability(self):
        module = parse_text("graph g {\n  a: i32 = const 1\n  t: i32 = core.i32.trace(value: a)\n  out r = t\n}")
        with self.assertRaises(NovaError):
            validate_module(module)
        module = parse_text("graph g {\n  a: i32 = const 1\n  t: i32 = core.i32.trace(value: a) using nope\n  out r = t\n}")
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_capability_authority_must_match_operation(self):
        module = parse_text("graph g {\n  capability c: Trace.Read\n  a: i32 = const 1\n"
                            "  t: i32 = core.i32.trace(value: a) using c\n  out r = t\n}")
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_pure_operation_rejects_capability(self):
        module = parse_text("graph g {\n  capability c: Trace.Write\n  a: i32 = const 1\n"
                            "  b: i32 = core.i32.add.checked(left: a, right: a) using c\n  out r = b\n}")
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_unordered_conflicting_effects_are_rejected(self):
        module = parse_text("""
graph g {
  capability log: Trace.Write
  a: i32 = const 1
  t1: i32 = core.i32.trace(value: a) using log
  t2: i32 = core.i32.trace(value: a) using log
  out r = t1
}
""")
        with self.assertRaises(NovaError) as ctx:
            validate_module(module)
        self.assertIn("ordering", str(ctx.exception))

    def test_malformed_capability_declarations(self):
        for source in ("graph g {\n  capability c: bad\n}", "graph g {\n  capability c: Trace.Write\n  capability c: Trace.Write\n}"):
            with self.assertRaises(NovaError):
                validate_module(parse_text(source))
        module = parse_text("graph g {\n}")
        module["graphs"][0]["capabilities"] = {"c": "not-an-authority"}
        with self.assertRaises(NovaError):
            validate_module(module)
        module["graphs"][0]["capabilities"] = []
        with self.assertRaises(NovaError):
            validate_module(module)

    def test_large_ordered_effect_chain_validates(self):
        # Exercise the validator's effect-order check at a scale where storing every
        # transitive ancestor per node would create quadratic memory growth.
        count = 25_000
        nodes = [{
            "id": "seed", "op": "core.const", "version": 1, "inputs": {},
            "outputs": {"value": "i32"}, "attributes": {"value": 1},
        }]
        previous = "seed"
        for index in range(count):
            current = f"trace_{index}"
            nodes.append({
                "id": current, "op": "core.i32.trace", "version": 1,
                "inputs": {"value": f"{previous}.value"},
                "outputs": {"value": "i32"}, "attributes": {},
                "capability": "log",
            })
            previous = current
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "large_effect_chain", "capabilities": {"log": "Trace.Write"},
                "nodes": nodes, "outputs": {"last": f"{previous}.value"},
            }],
        }
        order = validate_module(module)["large_effect_chain"]
        self.assertEqual(len(order), count + 1)

    def test_pure_graphs_unchanged_without_capabilities(self):
        module = parse_text("graph g {\n  a: i32 = const 2\n  out r = a\n}")
        self.assertEqual(execute_module(module), {"r": 2})


if __name__ == "__main__":
    unittest.main()


class EffectHandlerFailureTests(unittest.TestCase):
    def test_handler_failure_aborts_without_rolling_back_prior_host_effects(self):
        module = parse_text("""
graph g {
  capability log: Trace.Write
  value: i32 = const 1
  first: i32 = core.i32.trace(value: value) using log
  second: i32 = core.i32.trace(value: first) using log
  out result = second
}
""")
        for executor in (execute_module, execute_module_compiled):
            with self.subTest(executor=executor.__name__):
                seen = []

                def handler(value):
                    seen.append(value)
                    if len(seen) == 2:
                        raise RuntimeError("host trace handler failed")

                grant = Capability("Trace.Write", handler)
                with self.assertRaisesRegex(RuntimeError, "host trace handler failed"):
                    executor(module, None, {"log": grant})
                # Effects already performed by the host are observable and are not transactional.
                self.assertEqual(seen, [1, 1])
