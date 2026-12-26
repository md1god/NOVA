import copy
import random
import unittest

from nova.core import Budget, NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

from test_browser_verifier import NODE, run_js

SRC = open(__import__("pathlib").Path(__file__).resolve().parents[1] / "examples" / "collatz_loop.nova",
           encoding="utf-8").read()


def collatz(n):
    k = 0
    while n > 1:
        n = 3 * n + 1 if n % 2 else n // 2
        k += 1
    return k


def run_both(module, inputs):
    return execute_module(module, "main", {}, inputs), execute_module_compiled(module, "main", {}, inputs)


class LoopTests(unittest.TestCase):
    def test_matches_a_python_reference_on_both_executors(self):
        module = parse_text(SRC)
        rng = random.Random(7)
        for n in [1, 2, 3, 27, 97, 871] + [rng.randrange(1, 10**6) for _ in range(60)]:
            a, b = run_both(module, {"start": n})
            self.assertEqual(a, b)
            self.assertEqual(a, {"steps": collatz(n)})

    def test_iteration_limit_is_an_error_not_a_truncation(self):
        module = parse_text(SRC.replace("@max_iters: 1000", "@max_iters: 111"))
        self.assertEqual(run_both(module, {"start": 27})[0], {"steps": 111})  # exactly enough advances
        module = parse_text(SRC.replace("@max_iters: 1000", "@max_iters: 110"))
        for run in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "iteration limit"):
                run(module, "main", {}, {"start": 27})

    def test_omitted_next_state_is_carried_forward(self):
        source = """module carry
graph body {
  input x: i64
  input limit: i64
  one: i64 = const 1
  next_x: i64 = core.i64.add.checked(left: x, right: one)
  go: bool = core.i64.lt(left: next_x, right: limit)
  out continue = go
  out next_x = next_x
}
graph main {
  input start: i64
  input limit: i64
  result: i64 = core.loop.fold(x: start, limit: limit, @body: body, @max_iters: 10, @result: x)
  out result = result
}
"""
        module = parse_text(source)
        for run in (execute_module, execute_module_compiled):
            self.assertEqual(run(module, "main", {}, {"start": 1, "limit": 4}), {"result": 3})
            self.assertEqual(run(module, "main", {}, {"start": 5, "limit": 4}), {"result": 5})
        receipt = make_receipt(module, "main", {"start": 1, "limit": 4})
        self.assertEqual(receipt["result"], {"result": 3})
        self.assertEqual(verify_receipt(receipt), [])
        if NODE:
            self.assertEqual(run_js({"carry": receipt}), {"carry": "verified"})

    def test_budget_counts_loop_work(self):
        module = parse_text(SRC)
        with self.assertRaisesRegex(NovaError, "budget"):
            execute_module(module, "main", {}, {"start": 27}, None, None, Budget(max_steps=500))
        execute_module(module, "main", {}, {"start": 27}, None, None, Budget(max_steps=5000))

    def test_overflow_inside_the_body_propagates(self):
        module = parse_text(SRC)
        for run in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "overflow"):
                run(module, "main", {}, {"start": 2**63 - 1})

    def mutated(self, change):
        module = parse_text(SRC)
        change(module)
        return module

    def test_validation_rejects_malformed_loops(self):
        body = lambda m: m["graphs"][0]
        main = lambda m: m["graphs"][1]
        loop = lambda m: main(m)["nodes"][2]
        cases = {
            "unknown body": lambda m: loop(m)["attributes"].update(body="nope"),
            "bad max_iters": lambda m: loop(m)["attributes"].update(max_iters=0),
            "bool max_iters": lambda m: loop(m)["attributes"].update(max_iters=True),
            "unknown result": lambda m: loop(m)["attributes"].update(result="zzz"),
            "extra attribute": lambda m: loop(m)["attributes"].update(extra=1),
            "input mismatch": lambda m: loop(m)["inputs"].pop("steps"),
            "unknown next state": lambda m: body(m)["outputs"].update({"next_missing": "go.value"}),
            "continue not bool": lambda m: body(m)["outputs"].update({"continue": "next.value"}),
            "capability in body": lambda m: body(m).update({"capabilities": {"t": "Trace.Write"}}),
            "contract in body": lambda m: body(m).update({"requires": ["go"]}),
            "wrong output type": lambda m: loop(m)["outputs"].update(value="bool"),
            "unhashable loop output type": lambda m: loop(m)["outputs"].update(value=[]),
            "unknown body output producer": lambda m: body(m)["outputs"].update({"continue": "missing.value"}),
            "non-string body output reference": lambda m: body(m)["outputs"].update({"continue": 17}),
            "wrong body output port": lambda m: body(m)["outputs"].update({"continue": "go.missing"}),
            "non-object body node": lambda m: body(m)["nodes"].__setitem__(0, 17),
            "missing body node outputs": lambda m: body(m)["nodes"][0].pop("outputs"),
            "non-object body outputs": lambda m: body(m).update(outputs=None),
        }
        for name, change in cases.items():
            with self.assertRaises(NovaError, msg=name):
                execute_module(self.mutated(change), "main", {}, {"start": 3})

    def test_loop_body_rejects_scalar_statistical_operations(self):
        module = parse_text(SRC)
        body = module["graphs"][0]
        for node_id, value in (("a", 1), ("b", 9), ("c", 9), ("d", 1)):
            body["nodes"].append({
                "id": node_id, "op": "core.const", "version": 1, "inputs": {},
                "outputs": {"value": "i32"}, "attributes": {"value": value},
            })
        body["nodes"].append({
            "id": "raw_p", "op": "core.stats.fisher_exact", "version": 1,
            "inputs": {"a": "a.value", "b": "b.value", "c": "c.value", "d": "d.value"},
            "outputs": {"value": "f64"}, "attributes": {},
        })
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "array or statistical operations"):
                execute(module, "main", {}, {"start": 3})

    def test_loop_body_rejects_statistics_hidden_in_nested_conditional_regions(self):
        module = parse_text(SRC)
        body = module["graphs"][0]
        body["nodes"].append({
            "id": "nested_stat", "op": "core.region.if", "version": 1,
            "inputs": {"condition": "go.value"}, "outputs": {"value": "f64"},
            "attributes": {"then": "fisher_region", "else": "clean_region"},
        })
        module["graphs"].extend([
            {
                "name": "fisher_region",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "b", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 9}},
                    {"id": "c", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 9}},
                    {"id": "d", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "p", "op": "core.stats.fisher_exact", "version": 1,
                     "inputs": {"a": "a.value", "b": "b.value", "c": "c.value", "d": "d.value"},
                     "outputs": {"value": "f64"}, "attributes": {}},
                ],
                "outputs": {"value": "p.value"},
            },
            {
                "name": "clean_region",
                "nodes": [
                    {"id": "value", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "f64"}, "attributes": {"value": 0.5}},
                ],
                "outputs": {"value": "value.value"},
            },
        ])
        for execute in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "loop bodies may not reach array or statistical operations"):
                execute(module, "main", {}, {"start": 3})

    def test_loop_body_rejects_array_values_for_bounded_work_accounting(self):
        module = parse_text(SRC)
        body = module["graphs"][0]
        body["nodes"].append({
            "id": "array_work", "op": "core.const", "version": 1, "inputs": {},
            "outputs": {"value": "f64[]"}, "attributes": {"value": [1.0]},
        })
        for run in (execute_module, execute_module_compiled):
            with self.assertRaisesRegex(NovaError, "scalar values"):
                run(module, "main", {}, {"start": 3})

    def test_nested_loops_are_rejected(self):
        module = parse_text(SRC)
        module["graphs"][0]["nodes"].append(copy.deepcopy(module["graphs"][1]["nodes"][2]))
        with self.assertRaises(NovaError):
            execute_module(module, "main", {}, {"start": 3})

    def test_false_claim_is_refuted_by_a_verifiable_receipt(self):
        path = __import__("pathlib").Path(__file__).resolve().parents[1] / "examples" / "collatz_claim.nova"
        module = parse_text(path.read_text(encoding="utf-8"))
        r = make_receipt(module, "main", {"start": 837799})
        self.assertEqual(r["result"], {"steps": 524})
        self.assertEqual(r["contracts"]["outcome"], "violated")
        self.assertEqual(verify_receipt(r), [])
        self.assertEqual(make_receipt(module, "main", {"start": 27})["contracts"]["outcome"], "holds")

    def test_receipt_roundtrip_and_browser_verifies(self):
        r = make_receipt(parse_text(SRC), "main", {"start": 27})
        self.assertEqual(r["result"], {"steps": 111})
        self.assertEqual(verify_receipt(r), [])
        if NODE:
            self.assertEqual(run_js({"loop": r}), {"loop": "verified"})


if __name__ == "__main__":
    unittest.main()
