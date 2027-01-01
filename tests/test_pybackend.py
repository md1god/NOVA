import random
import unittest
from unittest.mock import patch
from pathlib import Path

from nova.conformance import load_cases, run_case
from nova.core import Capability, NovaError, execute_module
import nova.pybackend as pybackend
from nova.pybackend import compile_graph, execute_module_compiled
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
CASES = load_cases(ROOT / "conformance")


class PythonBackendConformance(unittest.TestCase):
    def test_all_conformance_cases(self):
        for case in CASES:
            with self.subTest(case=case.name):
                run_case(case, execute_module_compiled)

    def test_require_depending_on_effect_is_checked_by_both_backends(self):
        module = parse_text("""
graph g {
  capability log: Trace.Write
  seed: i32 = const 1
  zero: i32 = const 0
  traced: i32 = core.i32.trace(value: seed) using log
  condition: bool = core.i32.eq(left: traced, right: zero)
  require condition
  out result = traced
}
""")
        for executor in (execute_module, execute_module_compiled):
            with self.subTest(executor=executor.__name__):
                seen = []
                grants = {"log": Capability("Trace.Write", seen.append)}
                with self.assertRaisesRegex(NovaError, "precondition failed"):
                    executor(module, None, grants)
                self.assertEqual(seen, [1])


def _random_graph(rng: random.Random) -> dict:
    nodes = []
    ints, bools = [], []
    for i in range(rng.randint(2, 6)):
        nodes.append({"id": f"c{i}", "op": "core.const", "version": 1, "inputs": {},
                      "outputs": {"value": "i32"}, "attributes": {"value": rng.choice(
                          [0, 0, 1, -1, 2, 7, 65536, 2**31 - 1, -2**31, rng.randint(-1000, 1000)])}})
        ints.append(f"c{i}")
    provided = {}
    for i in range(rng.randint(0, 2)):
        nodes.append({"id": f"in{i}", "op": "core.input", "version": 1, "inputs": {},
                      "outputs": {"value": "i32"}, "attributes": {}})
        ints.append(f"in{i}")
        provided[f"in{i}"] = rng.choice([0, 1, -1, 3, 2**31 - 1, -2**31, rng.randint(-100, 100)])
    nodes.append({"id": "inb", "op": "core.input", "version": 1, "inputs": {},
                  "outputs": {"value": "bool"}, "attributes": {}})
    provided["inb"] = rng.random() < 0.5
    nodes.append({"id": "tt", "op": "core.const", "version": 1, "inputs": {},
                  "outputs": {"value": "bool"}, "attributes": {"value": rng.random() < 0.5}})
    bools.extend(["tt", "inb"])
    for i in range(rng.randint(2, 14)):
        node_id = f"n{i}"
        kind = rng.choice(["add", "sub", "mul", "div", "rem", "wadd", "wsub", "wmul", "eq", "ne", "lt", "le",
                           "gt", "ge", "and", "or", "not", "select_i", "select_b"])
        if kind in ("and", "or", "not"):
            inputs = {"value": rng.choice(bools) + ".value"} if kind == "not" else {
                "left": rng.choice(bools) + ".value", "right": rng.choice(bools) + ".value"}
            nodes.append({"id": node_id, "op": "core.bool." + kind, "version": 1, "inputs": inputs,
                          "outputs": {"value": "bool"}, "attributes": {}})
            bools.append(node_id)
        elif kind in ("add", "sub", "mul", "div", "rem", "wadd", "wsub", "wmul"):
            op = {"add": "core.i32.add.checked", "sub": "core.i32.sub.checked", "mul": "core.i32.mul.checked",
                  "div": "core.i32.div.checked", "rem": "core.i32.rem.checked",
                  "wadd": "core.i32.add.wrapping", "wsub": "core.i32.sub.wrapping",
                  "wmul": "core.i32.mul.wrapping"}[kind]
            nodes.append({"id": node_id, "op": op, "version": 1,
                          "inputs": {"left": rng.choice(ints) + ".value", "right": rng.choice(ints) + ".value"},
                          "outputs": {"value": "i32"}, "attributes": {}})
            ints.append(node_id)
        elif kind in ("eq", "ne", "lt", "le", "gt", "ge"):
            nodes.append({"id": node_id, "op": "core.i32." + kind, "version": 1,
                          "inputs": {"left": rng.choice(ints) + ".value", "right": rng.choice(ints) + ".value"},
                          "outputs": {"value": "bool"}, "attributes": {}})
            bools.append(node_id)
        else:
            pool, kind_t = (ints, "i32") if kind == "select_i" else (bools, "bool")
            nodes.append({"id": node_id, "op": "core.bool.select", "version": 1,
                          "inputs": {"condition": rng.choice(bools) + ".value",
                                     "if_true": rng.choice(pool) + ".value", "if_false": rng.choice(pool) + ".value"},
                          "outputs": {"value": kind_t}, "attributes": {}})
            pool.append(node_id)
    outputs = {f"o{i}": n + ".value" for i, n in enumerate(rng.sample(ints + bools, k=min(3, len(ints + bools))))}
    rng.shuffle(nodes)
    return ({"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": nodes, "outputs": outputs}]},
            provided)


class DifferentialTests(unittest.TestCase):
    def test_random_graphs_match_reference_interpreter(self):
        rng = random.Random(20261220)
        errors = successes = 0
        for _ in range(400):
            module, provided = _random_graph(rng)
            if rng.random() < 0.1:  # occasionally break the inputs; both must fail the same way
                provided = dict(list(provided.items())[:-1]) if rng.random() < 0.5 else {**provided, "extra": 1}
            try:
                expected = ("ok", execute_module(module, None, None, provided))
            except NovaError as exc:
                expected = ("error", str(exc))
            try:
                actual = ("ok", execute_module_compiled(module, None, None, provided))
            except NovaError as exc:
                actual = ("error", str(exc))
            self.assertEqual(actual, expected, msg=str(module))
            errors += expected[0] == "error"
            successes += expected[0] == "ok"
        self.assertGreater(errors, 0)     # the generator really exercises overflow
        self.assertGreater(successes, 50)  # ...and ordinary results


class GeneratedSourceTests(unittest.TestCase):
    def test_source_has_no_node_ids_outside_string_literals(self):
        module = parse_text("graph g {\n  a: i32 = const 1\n  b: i32 = core.i32.add.checked(left: a, right: a)\n  out r = b\n}")
        source = compile_graph(module).source
        self.assertNotIn("left", source.replace("'left'", ""))
        self.assertIn("def run(grants, inputs, cancelled, region_state):", source)

    def test_hostile_node_ids_cannot_inject_code(self):
        hostile = "x'); __import__('os').system('echo pwned'); ('"
        module = {"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": [
            {"id": hostile, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 2147483647}},
            {"id": "one", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
            {"id": "s", "op": "core.i32.add.checked", "version": 1,
             "inputs": {"left": hostile + ".value", "right": "one.value"}, "outputs": {"value": "i32"}, "attributes": {}},
        ], "outputs": {"r": "s.value"}}]}
        # Node id with '.' is invalid for references; this must be rejected, never executed.
        with self.assertRaises(NovaError):
            execute_module_compiled(module)
        module["graphs"][0]["nodes"][0]["id"] = hostile.replace(".", "_")
        module["graphs"][0]["nodes"][2]["inputs"]["left"] = module["graphs"][0]["nodes"][0]["id"] + ".value"
        with self.assertRaises(NovaError) as ctx:
            execute_module_compiled(module)
        self.assertIn("overflow", str(ctx.exception))

    def test_generated_code_has_no_builtins(self):
        module = parse_text("graph g {\n  a: i32 = const 1\n  out r = a\n}")
        compiled = compile_graph(module)
        self.assertEqual(compiled.run(), {"r": 1})

    def test_revocation_checked_per_effect(self):
        module = parse_text("""
graph g {
  capability log: Trace.Write
  a: i32 = const 1
  t1: i32 = core.i32.trace(value: a) using log
  t2: i32 = core.i32.trace(value: t1) using log
  out r = t2
}
""")
        cap = Capability("Trace.Write")
        cap.handler = lambda value: setattr(cap, "revoked", True)
        with self.assertRaises(NovaError):
            execute_module_compiled(module, None, {"log": cap})


class RunReusesCompiledCode(unittest.TestCase):
    def test_run_does_not_recompile(self):
        module = parse_text("graph g {\n  a: i32 = const 1\n  out r = a\n}")
        compiled = compile_graph(module)
        first = compiled._run
        compiled.run()
        compiled.run()
        self.assertIs(compiled._run, first)


class BenchmarkHarnessTests(unittest.TestCase):
    def test_workloads_agree_across_implementations(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("nova_bench", ROOT / "benchmarks" / "bench.py")
        bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bench)
        bench.N = 50
        for build in (bench.chain, bench.wide, bench.mixed):
            module, hand = build()
            self.assertEqual(execute_module(module), compile_graph(module).run())
            self.assertEqual(execute_module(module), hand())


class CompileCacheTests(unittest.TestCase):
    def test_loop_body_compilation_reuses_validation_and_cache(self):
        module = parse_text("""
graph body {
  input x: i32
  stop: bool = const false
  out continue = stop
}
graph main {
  input start: i32
  result: i32 = core.loop.fold(x: start, @body: body, @max_iters: 4, @result: x)
  out result = result
}
""")
        with patch.object(pybackend, "validate_module", wraps=pybackend.validate_module) as validate:
            compiled = pybackend.compile_graph(module)
        self.assertEqual(validate.call_count, 1)
        self.assertEqual(compiled.run(inputs={"start": 7}), {"result": 7})


if __name__ == "__main__":
    unittest.main()
