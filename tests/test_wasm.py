"""Differential tests of the experimental WebAssembly backend against the reference interpreter."""
import base64
import json
import random
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from nova import wasm
from nova.conformance import Skipped, load_cases, run_case
from nova.core import Limits, NovaError, execute_module, load_module
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
NODE = wasm.node_path()

I32B = [0, 1, -1, 2, -2, 3, 7, 65535, 65536, 2**31 - 1, -2**31, 2**31 - 2, -2**31 + 1, 46340, 46341]
I64B = [0, 1, -1, 2, -2, 3, 2**31, -2**31 - 1, 2**32, 2**62, 2**63 - 1, -2**63, -2**63 + 1, 3037000499,
        3037000500, 2**63 // 3]


def outcome(fn):
    try:
        return ("ok", fn())
    except NovaError as exc:
        return ("err", str(exc))


def node(nid, op, typ, inputs=None, attrs=None):
    return {"id": nid, "op": op, "version": 1, "inputs": {k: v + ".value" for k, v in (inputs or {}).items()},
            "outputs": {"value": typ}, "attributes": attrs or {}}


def random_module(rng):
    nodes, pools = [], {"i32": [], "i64": [], "bool": []}
    values = {"i32": I32B, "i64": I64B}
    for typ in ("i32", "i64", "bool"):
        for i in range(rng.randint(1, 3)):
            nid = f"in_{typ}{i}"
            nodes.append(node(nid, "core.input", typ))
            pools[typ].append(nid)
    for i in range(rng.randint(1, 3)):
        typ = rng.choice(["i32", "i64"])
        nodes.append(node(f"k{i}", "core.const", typ, attrs={"value": rng.choice(values[typ])}))
        pools[typ].append(f"k{i}")
    for i in range(rng.randint(3, 16)):
        nid = f"n{i}"
        kind = rng.choice(["arith", "arith", "cmp", "bool", "select", "cast"])
        typ = rng.choice(["i32", "i64"])
        pick = lambda t: rng.choice(pools[t])  # noqa: E731
        if kind == "arith":
            ops = ["add.checked", "sub.checked", "mul.checked", "div.checked", "rem.checked"]
            if typ == "i32":
                ops += ["add.wrapping", "sub.wrapping", "mul.wrapping"]
            nodes.append(node(nid, f"core.{typ}.{rng.choice(ops)}", typ, {"left": pick(typ), "right": pick(typ)}))
            pools[typ].append(nid)
        elif kind == "cmp":
            nodes.append(node(nid, f"core.{typ}.{rng.choice(['eq', 'ne', 'lt', 'le', 'gt', 'ge'])}", "bool",
                              {"left": pick(typ), "right": pick(typ)}))
            pools["bool"].append(nid)
        elif kind == "bool":
            op = rng.choice(["and", "or", "not"])
            ins = {"value": pick("bool")} if op == "not" else {"left": pick("bool"), "right": pick("bool")}
            nodes.append(node(nid, f"core.bool.{op}", "bool", ins))
            pools["bool"].append(nid)
        elif kind == "select":
            t = rng.choice(["i32", "i64", "bool"])
            nodes.append(node(nid, "core.bool.select", t,
                              {"condition": pick("bool"), "if_true": pick(t), "if_false": pick(t)}))
            pools[t].append(nid)
        elif rng.random() < 0.5:
            nodes.append(node(nid, "core.i32.to_i64", "i64", {"value": pick("i32")}))
            pools["i64"].append(nid)
        else:
            nodes.append(node(nid, "core.i64.to_i32.checked", "i32", {"value": pick("i64")}))
            pools["i32"].append(nid)
    all_ids = [(n["id"], n["outputs"]["value"]) for n in nodes if n["op"] != "core.input" or True]
    graph = {"name": "main", "nodes": nodes,
             "outputs": {f"o{i}": f"{nid}.value" for i, (nid, _) in enumerate(rng.sample(all_ids, min(4, len(all_ids))))}}
    bools = [n["id"] for n in nodes if n["outputs"]["value"] == "bool"]
    if rng.random() < 0.3:
        graph["requires"] = rng.sample(bools, 1)
    if rng.random() < 0.3:
        graph["ensures"] = rng.sample(bools, 1)
    inputs = [(n["id"], n["outputs"]["value"]) for n in nodes if n["op"] == "core.input"]
    return {"format": "nova.graph/0.1", "module": "rand", "graphs": [graph]}, inputs


def random_inputs(rng, inputs):
    return {name: (rng.random() < 0.5 if t == "bool" else rng.choice(I32B if t == "i32" else I64B))
            if rng.random() < 0.8 else
            (rng.random() < 0.5 if t == "bool" else rng.randint(-2**31, 2**31 - 1) if t == "i32"
             else rng.randint(-2**63, 2**63 - 1)) for name, t in inputs}


@unittest.skipUnless(NODE, "node is not installed")
class ConformanceDifferential(unittest.TestCase):
    def test_every_supported_case_conforms_and_the_rest_is_reported_unsupported(self):
        passed = skipped = 0
        for case in load_cases(ROOT / "conformance"):
            try:
                run_case(case, wasm.execute_module_wasm)
            except Skipped as exc:
                self.assertIn("unsupported by the wasm backend", str(exc))
                skipped += 1
            else:
                passed += 1
        self.assertGreaterEqual(passed, 80)
        self.assertGreater(skipped, 0)

    def test_supported_valid_and_invalid_cases_both_present(self):
        kinds = set()
        for case in load_cases(ROOT / "conformance"):
            try:
                run_case(case, wasm.execute_module_wasm)
                kinds.add(case.kind)
            except Skipped:
                pass
        self.assertEqual(kinds, {"valid", "invalid"})


@unittest.skipUnless(NODE, "node is not installed")
class WasmBatchResourceLimitTests(unittest.TestCase):
    def setUp(self):
        self.program = wasm.compile_graph(parse_text("""graph main {
  value: i32 = const 1
  out value = value
}
"""), "main")

    def test_empty_batch_returns_without_starting_node(self):
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            self.assertEqual(wasm.run_batch([]), [])

    def test_job_count_limit_is_checked_before_node_lookup(self):
        jobs = [(self.program, {})] * (wasm.MAX_BATCH_JOBS + 1)
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            with self.assertRaisesRegex(NovaError, "exceeds 1024 jobs"):
                wasm.run_batch(jobs)

    def test_total_binary_size_limit_is_checked_before_node_lookup(self):
        part = wasm.MAX_BATCH_WASM_BYTES // 2 + 1
        large = wasm.WasmProgram(b"x" * part, "main", [], [], [])
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            with self.assertRaisesRegex(NovaError, "binaries exceed"):
                wasm.run_batch([(large, {}), (large, {})])

    def test_batch_rejects_aggregate_wasm_linear_memory_before_node_lookup(self):
        module = parse_text("""graph main {
  input matrix: f64[]
  rows: i32 = const 1
  columns: i32 = const 1
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
}
""")
        program = wasm.compile_graph(module, "main")
        self.assertGreater(program.memory_plan.memory_bytes, 0)
        jobs = [(program, {"matrix": []})] * (
            wasm.MAX_BATCH_LINEAR_MEMORY_BYTES // program.memory_plan.memory_bytes + 1
        )
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            with self.assertRaisesRegex(NovaError, "batch linear memory exceeds"):
                wasm.run_batch(jobs)

    def test_unknown_input_keeps_reference_binder_diagnostic(self):
        with patch.object(wasm, "node_path", return_value="node"), \
                patch.object(wasm.subprocess, "run", side_effect=AssertionError("Node must not run")):
            results = wasm.run_batch([(self.program, {"unknown": 1})])
        self.assertIsInstance(results[0], NovaError)
        self.assertIn("unknown input", str(results[0]))

    def test_malformed_signature_arity_is_a_nova_error(self):
        malformed = wasm.WasmProgram(
            self.program.wasm, "main", [("input",)], [], []
        )
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            with self.assertRaisesRegex(NovaError, "invalid input signature"):
                wasm.run_batch([(malformed, {})])

    def test_malformed_signature_type_is_a_nova_error(self):
        malformed = wasm.WasmProgram(
            self.program.wasm, "main", [("input", [])], [], []
        )
        with patch.object(wasm, "node_path", side_effect=AssertionError("Node must not start")):
            with self.assertRaisesRegex(NovaError, "invalid input signature"):
                wasm.run_batch([(malformed, {})])


class WasmBatchResponseTests(unittest.TestCase):
    def test_batch_accepts_typed_array_output_object(self):
        module = parse_text("""graph main {
  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
}
""")
        program = wasm.compile_graph(module, "main")
        packed = wasm.wasm_memory.pack_f64_array((1.0, 3.0, 2.0, 4.0))
        array_output = {
            "type": "f64[]",
            "length": 4,
            "data": base64.b64encode(packed).decode("ascii"),
        }
        fake = SimpleNamespace(
            returncode=0,
            stdout=json.dumps([{"status": 0, "outs": [array_output]}]),
            stderr="",
        )
        with patch.object(wasm, "node_path", return_value="node"), \
                patch.object(wasm.subprocess, "run", return_value=fake):
            result = wasm.run_batch([(program, {"matrix": [1.0, 2.0, 3.0, 4.0]})])
        self.assertEqual(result, [{"result": [1.0, 3.0, 2.0, 4.0]}])

    def test_array_output_decoder_accepts_typed_node_payload(self):
        packed = wasm.wasm_memory.pack_f64_array((1.25, -2.5))
        payload = {
            "type": "f64[]",
            "length": 2,
            "data": base64.b64encode(packed).decode("ascii"),
        }
        self.assertEqual(wasm._decode_wasm_output(payload, "f64[]"), [1.25, -2.5])

    def test_array_output_decoder_rejects_inconsistent_length(self):
        packed = wasm.wasm_memory.pack_f64_array((1.25, -2.5))
        payload = {
            "type": "f64[]",
            "length": 3,
            "data": base64.b64encode(packed).decode("ascii"),
        }
        with self.assertRaisesRegex(NovaError, "inconsistent f64\\[\\] output length"):
            wasm._decode_wasm_output(payload, "f64[]")

    def test_batch_translates_node_timeout_and_launch_failures(self):
        program = wasm.compile_graph(parse_text("""graph main {
  value: i32 = const 1
  out value = value
}
"""), "main")
        cases = (
            (subprocess.TimeoutExpired("node", 300), "Node timed out"),
            (OSError("executable missing"), "Could not start Node"),
        )
        for failure, message in cases:
            with self.subTest(failure=type(failure).__name__), \
                    patch.object(wasm, "node_path", return_value="node"), \
                    patch.object(wasm.subprocess, "run", side_effect=failure):
                with self.assertRaisesRegex(NovaError, message):
                    wasm.run_batch([(program, {})])

    def test_batch_returns_runtime_errors_for_their_own_jobs(self):
        module = parse_text("graph main {\n  one: i32 = const 1\n  out result = one\n}\n")
        program = wasm.compile_graph(module, "main")
        response = '[{"error": "synthetic failure"}, {"status": 0, "outs": ["2"]}]'
        fake = SimpleNamespace(returncode=0, stdout=response, stderr="")
        with patch.object(wasm, "node_path", return_value="node"):
            with patch.object(wasm.subprocess, "run", return_value=fake):
                results = wasm.run_batch([(program, {}), (program, {})])
        self.assertEqual(len(results), 2)
        self.assertIsInstance(results[0], NovaError)
        self.assertIn("synthetic failure", str(results[0]))
        self.assertEqual(results[1], {"result": 2})

    def test_batch_rejects_noncanonical_scalar_output_values(self):
        cases = (
            ("i32", "not-an-integer", "non-integer"),
            ("bool", "2", "invalid WebAssembly bool"),
            ("i32", str(2**31), "out-of-range i32"),
        )
        for value_type, output, expected in cases:
            source = f"""graph main {{
  value: {value_type} = const {("true" if value_type == "bool" else "1")}
  out result = value
}}
"""
            program = wasm.compile_graph(parse_text(source), "main")
            fake = SimpleNamespace(
                returncode=0, stdout=json.dumps([{"status": 0, "outs": [output]}]), stderr=""
            )
            with self.subTest(value_type=value_type, output=output), \
                    patch.object(wasm, "node_path", return_value="node"), \
                    patch.object(wasm.subprocess, "run", return_value=fake):
                with self.assertRaisesRegex(NovaError, expected):
                    wasm.run_batch([(program, {})])

    def test_batch_rejects_missing_or_extra_node_results(self):
        module = parse_text("graph main {\n  one: i32 = const 1\n  out result = one\n}\n")
        program = wasm.compile_graph(module, "main")
        cases = (
            ("[]", "0 results for 1 jobs"),
            ('[{"status": 0, "outs": ["1"]}, {"status": 0, "outs": ["2"]}]',
             "2 results for 1 jobs"),
        )
        for response, expected in cases:
            fake = SimpleNamespace(returncode=0, stdout=response, stderr="")
            with self.subTest(response=response), patch.object(wasm, "node_path", return_value="node"), \
                    patch.object(wasm.subprocess, "run", return_value=fake):
                with self.assertRaisesRegex(NovaError, expected):
                    wasm.run_batch([(program, {})])


class RandomDifferential(unittest.TestCase):
    def test_random_i32_i64_graphs_match_the_interpreter(self):
        rng = random.Random(20261223)
        jobs, expected = [], []
        for _ in range(300):
            module, inputs = random_module(rng)
            program = wasm.compile_graph(module)
            for _ in range(3):
                given = random_inputs(rng, inputs)
                jobs.append((program, given))
                expected.append(outcome(lambda: execute_module(module, None, None, given)))
        got = wasm.run_batch(jobs)
        errors = oks = 0
        for (program, given), want, have in zip(jobs, expected, got):
            have = ("err", str(have)) if isinstance(have, NovaError) else ("ok", have)
            self.assertEqual(have, want, f"inputs {given}")
            errors += want[0] == "err"
            oks += want[0] == "ok"
        self.assertEqual(len(jobs), 900)
        self.assertGreater(errors, 50)  # the generator must exercise failure paths too
        self.assertGreater(oks, 200)

    def test_each_error_kind_is_reached_with_interpreter_messages(self):
        src = """module m
graph g {
  input a: i64
  input b: i64
  input c: i32
  d: i64 = core.i64.div.checked(left: a, right: b)
  out d = d
}
graph h {
  input a: i64
  input b: i64
  m: i64 = core.i64.mul.checked(left: a, right: b)
  s: i64 = core.i64.add.checked(left: a, right: b)
  n: i32 = core.i64.to_i32.checked(value: m)
  out s = s
  out n = n
}
"""
        module = parse_text(src)
        cases = [("g", {"a": -2**63, "b": -1, "c": 0}), ("g", {"a": 5, "b": 0, "c": 0}),
                 ("h", {"a": 2**62, "b": 2}), ("h", {"a": 2**63 - 1, "b": 1}), ("h", {"a": 70000, "b": 70000}),
                 ("h", {"a": -2**63, "b": -1}), ("h", {"a": 3, "b": 4}), ("h", {"a": 1}), ("h", {"a": 1, "b": 2**63})]
        for graph, given in cases:
            want = outcome(lambda: execute_module(module, graph, None, given))
            have = outcome(lambda: wasm.execute_module_wasm(module, graph, None, given))
            self.assertEqual(have, want, (graph, given))


@unittest.skipUnless(NODE, "node is not installed")
class LoopTests(unittest.TestCase):
    def test_collatz_loop_example_matches(self):
        module = load_module(ROOT / "examples" / "collatz_loop.nova")
        for start in [1, 2, 3, 6, 7, 27, 97, 871, 6171, 837799]:
            self.assertEqual(wasm.execute_module_wasm(module, None, None, {"start": start}),
                             execute_module(module, None, None, {"start": start}))
        self.assertEqual(wasm.execute_module_wasm(module, "main", None, {"start": 27}), {"steps": 111})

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
        for given, expected in [({"start": 1, "limit": 4}, {"result": 3}),
                                ({"start": 5, "limit": 4}, {"result": 5})]:
            self.assertEqual(wasm.execute_module_wasm(module, "main", None, given), expected)
            self.assertEqual(wasm.execute_module_wasm(module, "main", None, given),
                             execute_module(module, "main", None, given))

    def test_collatz_claim_holds_then_is_refuted(self):
        module = load_module(ROOT / "examples" / "collatz_claim.nova")
        self.assertEqual(wasm.execute_module_wasm(module, "main", None, {"start": 27}), {"steps": 111})
        want = outcome(lambda: execute_module(module, "main", None, {"start": 837799}))
        have = outcome(lambda: wasm.execute_module_wasm(module, "main", None, {"start": 837799}))
        self.assertEqual(have, want)
        self.assertEqual(have[0], "err")
        self.assertIn("postcondition failed", have[1])

    def test_iteration_limit_and_body_overflow_are_errors(self):
        module = load_module(ROOT / "examples" / "collatz_loop.nova")
        tight = load_module(ROOT / "examples" / "collatz_loop.nova")
        for n in tight["graphs"][1]["nodes"]:
            if n["op"] == "core.loop.fold":
                n["attributes"]["max_iters"] = 10
        want = outcome(lambda: execute_module(tight, None, None, {"start": 27}))
        have = outcome(lambda: wasm.execute_module_wasm(tight, None, None, {"start": 27}))
        self.assertEqual(have, want)
        self.assertIn("iteration limit", have[1])
        # exactly at the limit: 111 advances are needed for 27
        for n in tight["graphs"][1]["nodes"]:
            if n["op"] == "core.loop.fold":
                n["attributes"]["max_iters"] = 111
        self.assertEqual(wasm.execute_module_wasm(tight, None, None, {"start": 27}), {"steps": 111})
        for n in tight["graphs"][1]["nodes"]:
            if n["op"] == "core.loop.fold":
                n["attributes"]["max_iters"] = 110
        self.assertEqual(outcome(lambda: wasm.execute_module_wasm(tight, None, None, {"start": 27}))[0], "err")
        # 3n+1 overflows i64 inside the body
        big = {"start": 2**63 - 1}
        self.assertEqual(outcome(lambda: wasm.execute_module_wasm(module, None, None, big)),
                         outcome(lambda: execute_module(module, None, None, big)))

    def test_i32_and_bool_state(self):
        src = """module m
graph body {
  input i: i32
  input flag: bool
  one: i32 = const 1
  lim: i32 = const 5
  j: i32 = core.i32.add.checked(left: i, right: one)
  nf: bool = core.bool.not(value: flag)
  go: bool = core.i32.lt(left: i, right: lim)
  out continue = go
  out next_i = j
  out next_flag = nf
}
graph main {
  input start: i32
  f: bool = const false
  r: bool = core.loop.fold(i: start, flag: f, @body: body, @max_iters: 100, @result: flag)
  out r = r
}
"""
        module = parse_text(src)
        for start in [-3, 0, 4, 5, 6, 50]:
            self.assertEqual(outcome(lambda: wasm.execute_module_wasm(module, None, None, {"start": start})),
                             outcome(lambda: execute_module(module, None, None, {"start": start})), start)


def conditional_depth_module(region_count: int) -> dict:
    graphs = [{
        "name": "leaf",
        "nodes": [node("x", "core.input", "i64")],
        "outputs": {"value": "x.value"},
    }]
    for index in reversed(range(region_count)):
        child = f"region_{index + 1}" if index + 1 < region_count else "leaf"
        graphs.append({
            "name": f"region_{index}",
            "nodes": [
                node("x", "core.input", "i64"),
                node("choose", "core.const", "bool", attrs={"value": True}),
                node("nested", "core.region.if", "i64",
                     {"condition": "choose", "x": "x"},
                     {"then": child, "else": "leaf"}),
            ],
            "outputs": {"value": "nested.value"},
        })
    graphs.append({
        "name": "main",
        "nodes": [
            node("condition", "core.input", "bool"),
            node("x", "core.input", "i64"),
            node("nested", "core.region.if", "i64",
                 {"condition": "condition", "x": "x"},
                 {"then": "region_0" if region_count else "leaf", "else": "leaf"}),
        ],
        "outputs": {"answer": "nested.value"},
    })
    return {"format": "nova.graph/0.1", "module": "conditional-depth", "graphs": graphs}


@unittest.skipUnless(NODE, "node is not installed")
class ConditionalRegionTests(unittest.TestCase):
    def test_region_work_limit_uses_worst_case_selected_branch_cost(self):
        module = conditional_depth_module(0)
        with self.assertRaisesRegex(wasm.WasmUnsupported, "worst-case work"):
            wasm.compile_graph(module, "main", Limits(max_region_work=0))
        wasm.compile_graph(module, "main", Limits(max_region_work=1))

    def test_region_work_limit_multiplies_conditional_cost_inside_loop(self):
        module = parse_text("""module conditional_loop
graph then_region {
  input x: i64
  out value = x
}
graph else_region {
  input x: i64
  out value = x
}
graph body {
  input choose: bool
  input x: i64
  stop: bool = const false
  value: i64 = core.region.if(condition: choose, x: x, @then: then_region, @else: else_region)
  out continue = stop
  out next_x = value
}
graph main {
  input choose: bool
  input start: i64
  result: i64 = core.loop.fold(choose: choose, x: start, @body: body, @max_iters: 2, @result: x)
  out result = result
}
""")
        # The body can be evaluated max_iters + 1 times. Each evaluation selects
        # one one-node region, so the conservative upper bound is three visits.
        with self.assertRaisesRegex(wasm.WasmUnsupported, "worst-case work 3"):
            wasm.compile_graph(module, "main", Limits(max_region_work=2))
        wasm.compile_graph(module, "main", Limits(max_region_work=3))

    def test_nested_conditional_example_matches_reference(self):
        module = load_module(ROOT / "examples" / "nested_conditional_region.nova")
        cases = (
            ({"outer": True, "inner": True, "x": 40}, {"answer": 42}),
            ({"outer": True, "inner": False, "x": 40}, {"answer": 41}),
            ({"outer": False, "inner": True, "x": 40}, {"answer": 39}),
            ({"outer": False, "inner": False, "x": 40}, {"answer": 38}),
        )
        for given, expected in cases:
            self.assertEqual(wasm.execute_module_wasm(module, "main", None, given), expected)
            self.assertEqual(execute_module(module, "main", None, given), expected)

    def test_nested_conditional_is_lazy_and_propagates_selected_branch_errors(self):
        module = load_module(ROOT / "examples" / "nested_conditional_region.nova")
        module["graphs"].append({
            "name": "dangerous",
            "nodes": [
                node("x", "core.input", "i64"),
                node("zero", "core.const", "i64", attrs={"value": 0}),
                node("bad", "core.i64.div.checked", "i64", {"left": "x", "right": "zero"}),
            ],
            "outputs": {"value": "bad.value"},
        })
        nested_true = next(g for g in module["graphs"] if g["name"] == "nested_true")
        conditional = next(n for n in nested_true["nodes"] if n["op"] == "core.region.if")
        conditional["attributes"]["else"] = "dangerous"

        selected = {"outer": True, "inner": True, "x": 40}
        self.assertEqual(wasm.execute_module_wasm(module, "main", None, selected), {"answer": 42})
        self.assertEqual(execute_module(module, "main", None, selected), {"answer": 42})

        failing = {"outer": True, "inner": False, "x": 40}
        expected = outcome(lambda: execute_module(module, "main", None, failing))
        actual = outcome(lambda: wasm.execute_module_wasm(module, "main", None, failing))
        self.assertEqual(actual, expected)
        self.assertEqual(actual[0], "err")
        self.assertIn("division by zero", actual[1])

    def test_depth_limit_accepts_16_and_rejects_17_levels(self):
        allowed = conditional_depth_module(15)
        self.assertEqual(
            wasm.execute_module_wasm(allowed, "main", None, {"condition": True, "x": 7}),
            {"answer": 7},
        )
        too_deep = conditional_depth_module(16)
        with self.assertRaisesRegex(NovaError, "nesting exceeds 16 levels"):
            wasm.compile_graph(too_deep, "main")

    def test_conditional_inside_loop_body_matches_reference(self):
        source = """module conditional_loop
graph increment {
  input x: i64
  one: i64 = const 1
  value: i64 = core.i64.add.checked(left: x, right: one)
  out value = value
}
graph identity {
  input x: i64
  out value = x
}
graph body {
  input x: i64
  input limit: i64
  go: bool = core.i64.lt(left: x, right: limit)
  next_x: i64 = core.region.if(condition: go, x: x, @then: increment, @else: identity)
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
        for given in (
            {"start": 1, "limit": 4},
            {"start": 4, "limit": 4},
            {"start": 5, "limit": 4},
        ):
            expected = outcome(lambda: execute_module(module, "main", None, given))
            actual = outcome(lambda: wasm.execute_module_wasm(module, "main", None, given))
            self.assertEqual(actual, expected, given)
            self.assertEqual(actual[0], "ok")


@unittest.skipUnless(NODE, "node is not installed")
@unittest.skipUnless(NODE, "node is not installed")
class U64WasmTests(unittest.TestCase):
    def run_both(self, source, inputs):
        module = parse_text(source)
        expected = execute_module(module, inputs=inputs)
        actual = wasm.execute_module_wasm(module, None, None, inputs)
        self.assertEqual(actual, expected)

    def test_u64_high_bit_inputs_constants_and_unsigned_comparisons(self):
        self.run_both("""module u64_wasm
graph main {
 input a: u64
 input b: u64
 high: u64 = const 18446744073709551615
 added: u64 = core.u64.add.checked(left: a, right: b)
 subtracted: u64 = core.u64.sub.checked(left: a, right: b)
 quotient: u64 = core.u64.div.checked(left: a, right: b)
 remainder: u64 = core.u64.rem.checked(left: a, right: b)
 less: bool = core.u64.lt(left: a, right: high)
 greater: bool = core.u64.gt(left: high, right: a)
 out high = high
 out added = added
 out subtracted = subtracted
 out quotient = quotient
 out remainder = remainder
 out less = less
 out greater = greater
}
""", {"a": 2**63 + 5, "b": 7})

    def test_u64_checked_overflow_underflow_and_division_by_zero(self):
        cases = [
            ("core.u64.add.checked", 2**64 - 1, 1),
            ("core.u64.sub.checked", 0, 1),
            ("core.u64.mul.checked", 2**64 - 1, 2),
            ("core.u64.div.checked", 7, 0),
            ("core.u64.rem.checked", 7, 0),
        ]
        for op, left, right in cases:
            source = f"""module u64_error
graph main {{
 input left: u64
 input right: u64
 result: u64 = {op}(left: left, right: right)
 out result = result
}}
"""
            module = parse_text(source)
            expected = outcome(lambda: execute_module(module, inputs={"left": left, "right": right}))
            actual = outcome(lambda: wasm.execute_module_wasm(module, None, None,
                                                               {"left": left, "right": right}))
            self.assertEqual(actual, expected, op)

    def test_u64_multiply_and_unsigned_cast_boundaries(self):
        self.run_both("""module u64_mul
graph main {
 input a: u64
 input b: u64
 result: u64 = core.u64.mul.checked(left: a, right: b)
 out result = result
}
""", {"a": 2**32, "b": 2**32 - 1})
        self.run_both("""module u64_cast
graph main {
 input signed: i64
 converted: u64 = core.i64.to_u64.checked(value: signed)
 back: i64 = core.u64.to_i64.checked(value: converted)
 out back = back
}
""", {"signed": 2**63 - 1})
        source = """module u64_cast_error
graph main {
 input value: u64
 result: i64 = core.u64.to_i64.checked(value: value)
 out result = result
}
"""
        module = parse_text(source)
        for value in (2**63, 2**64 - 1):
            expected = outcome(lambda: execute_module(module, inputs={"value": value}))
            actual = outcome(lambda: wasm.execute_module_wasm(module, None, None, {"value": value}))
            self.assertEqual(actual, expected)

    def test_i64_to_u64_rejects_negative(self):
        source = """module i64_u64_error
graph main {
 input value: i64
 result: u64 = core.i64.to_u64.checked(value: value)
 out result = result
}
"""
        module = parse_text(source)
        expected = outcome(lambda: execute_module(module, inputs={"value": -1}))
        actual = outcome(lambda: wasm.execute_module_wasm(module, None, None, {"value": -1}))
        self.assertEqual(actual, expected)


class UnsupportedTests(unittest.TestCase):
    def check(self, src, **inputs):
        with self.assertRaises(wasm.WasmUnsupported) as ctx:
            wasm.execute_module_wasm(parse_text(src), None, None, inputs)
        self.assertIn("unsupported by the wasm backend", str(ctx.exception))

    def test_f64(self):
        self.check("module m\ngraph main {\n  input x: f64\n  y: f64 = core.f64.add(left: x, right: x)\n  out y = y\n}\n", x=1.0)

    def test_s2_5_power_operations_remain_unsupported(self):
        self.check("""module m
graph main {
 control: f64 = const 0.2
 treatment: f64 = const 0.5
 n: i32 = const 12
 simulations: i32 = const 120
 seed: i32 = const 17
 alpha: f64 = const 0.05
 result: f64 = core.stats.power.two_proportion(control_probability: control, treatment_probability: treatment, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
 out result = result
}
""")

    def test_matrix_transpose_rectangular_array_abi(self):
        module = parse_text("""module m
graph main {
 input matrix: f64[]
 rows: i32 = const 2
 columns: i32 = const 3
 result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
 out result = result
}
""")
        self.assertTrue(wasm.compile_graph(module, "main").wasm.startswith(b"\x00asm\x01\x00\x00\x00"))
        inputs = {"matrix": [1.0, -2.5, 3.25, 4.0, 5.5, -6.0]}
        expected = execute_module(module, inputs=inputs)
        actual = wasm.execute_module_wasm(module, None, None, inputs)
        self.assertEqual(actual, expected)
        self.assertEqual(actual["result"], [1.0, 4.0, -2.5, 5.5, 3.25, -6.0])
        # A completed transpose must leave the loop, not branch back to its header.
        self.assertEqual(len(actual["result"]), 6)

    def test_matrix_transpose_randomized_batch_matches_reference_bit_for_bit(self):
        module = parse_text("""graph main {
  input matrix: f64[]
  input rows: i32
  input columns: i32
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
}
""")
        program = wasm.compile_graph(module, "main")
        generator = random.Random(20261230)
        jobs = []
        expected = []
        for rows, columns in ((1, 1), (2, 3), (3, 2), (4, 5)):
            values = [generator.uniform(-1e100, 1e100) for _ in range(rows * columns)]
            inputs = {"matrix": values, "rows": rows, "columns": columns}
            jobs.append((program, inputs))
            expected.append(execute_module(module, inputs=inputs)["result"])
        actual = wasm.run_batch(jobs)
        self.assertEqual(len(actual), len(expected))
        for result, reference in zip(actual, expected):
            self.assertIsInstance(result, dict)
            self.assertEqual(
                wasm.wasm_memory.pack_f64_array(result["result"]),
                wasm.wasm_memory.pack_f64_array(reference),
            )

    def test_matrix_transpose_preserves_signed_zero_subnormal_and_extreme_f64_bits(self):
        module = parse_text("""graph main {
  input matrix: f64[]
  rows: i32 = const 2
  columns: i32 = const 2
  result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
  out result = result
}
""")
        values = [-0.0, 5e-324, -1.0e300, 1.7976931348623157e308]
        expected = execute_module(module, inputs={"matrix": values})
        actual = wasm.execute_module_wasm(module, None, None, {"matrix": values})
        self.assertEqual(
            wasm.wasm_memory.pack_f64_array(actual["result"]),
            wasm.wasm_memory.pack_f64_array(expected["result"]),
        )

    def test_matrix_transpose_rejects_shape_and_work_overruns(self):
        source = """module m
graph main {
 input matrix: f64[]
 input rows: i32
 input columns: i32
 result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
 out result = result
}
"""
        module = parse_text(source)
        with self.assertRaises(NovaError):
            wasm.execute_module_wasm(module, None, None, {
                "matrix": [1.0, 2.0, 3.0], "rows": 2, "columns": 2
            })
        for rows, columns in ((0, 1), (1, -1)):
            with self.subTest(rows=rows, columns=columns), self.assertRaises(NovaError):
                wasm.execute_module_wasm(module, None, None, {
                    "matrix": [1.0], "rows": rows, "columns": columns
                })
        with self.assertRaises(NovaError):
            wasm.execute_module_wasm(module, None, None, {
                "matrix": [1.0, 2.0, 3.0, 4.0], "rows": 2, "columns": 2
            }, limits=Limits(max_matrix_work=3))

    def test_seeded_rectangular_transpose_matches_reference_interpreter(self):
        if NODE is None:
            self.skipTest("Node.js is required for WASM execution")
        rng = random.Random(0x53493134)
        for rows, columns in ((1, 1), (1, 5), (5, 1), (2, 3), (3, 2), (4, 4)):
            source = f"""module wasm_matrix_oracle
graph main {{
 input matrix: f64[]
 rows: i32 = const {rows}
 columns: i32 = const {columns}
 result: f64[] = core.f64m.transpose(matrix: matrix, rows: rows, columns: columns)
 out result = result
}}
"""
            for _ in range(8):
                values = [rng.uniform(-1e4, 1e4) for _ in range(rows * columns)]
                expected = execute_module(parse_text(source), inputs={"matrix": values})
                actual = wasm.execute_module_wasm(parse_text(source), inputs={"matrix": values})
                self.assertEqual(actual, expected)

    def test_matrix_matmul_remains_unsupported(self):
        self.check("""module m
graph main {
 input left: f64[]
 input right: f64[]
 rows: i32 = const 2
 inner: i32 = const 2
 columns: i32 = const 2
 result: f64[] = core.f64m.matmul(left: left, right: right, rows: rows, inner: inner, columns: columns)
 out result = result
}
""", left=[1.0, 2.0, 3.0, 4.0], right=[5.0, 6.0, 7.0, 8.0])

    def test_f64_array(self):
        self.check("module m\ngraph main {\n  input x: f64[]\n  out x = x\n}\n", x=[1.0])

    def test_capability_and_trace(self):
        self.check("module m\ngraph main {\n  capability log: Trace.Write\n  input x: i32\n"
                   "  t: i32 = core.i32.trace(value: x) using log\n  out t = t\n}\n", x=1)

    def test_validation_errors_are_still_the_interpreters(self):
        module = {"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": [
            node("a", "core.const", "i32", attrs={"value": 1}),
            node("b", "core.i32.add.checked", "i32", {"left": "a", "right": "missing"})]}]}
        self.assertEqual(outcome(lambda: wasm.execute_module_wasm(module)), outcome(lambda: execute_module(module)))


class NoNodeTest(unittest.TestCase):
    def test_compilation_needs_no_node(self):
        module = load_module(ROOT / "examples" / "collatz_loop.nova")
        program = wasm.compile_graph(module)
        self.assertTrue(program.wasm.startswith(b"\x00asm\x01\x00\x00\x00"))


    def test_uleb_rejects_negative_and_bool(self):
        from nova.wasm import _uleb
        with self.assertRaises(Exception):
            _uleb(-1)
        with self.assertRaises(Exception):
            _uleb(True)
        with self.assertRaises(Exception):
            _uleb(False)
        # valid
        self.assertEqual(_uleb(0), b"\x00")
        self.assertEqual(_uleb(127), b"\x7f")


if __name__ == "__main__":
    unittest.main()
