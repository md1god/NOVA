import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from nova import DEFAULT_LIMITS, Limits, NovaError, execute_module, load_module, validate_module
from nova.pybackend import compile_graph
from nova.limits import BudgetMeter, Budgets
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent


def const(node_id):
    return {"id": node_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"},
            "attributes": {"value": 1}}


def module(graphs):
    return {"format": "nova.graph/0.1", "graphs": graphs}


def graph(name, nodes, **extra):
    return {"name": name, "nodes": nodes, "outputs": {}, **extra}


class LimitTests(unittest.TestCase):
    def test_defaults_accept_ordinary_modules(self):
        validate_module(module([graph("g", [const("a")])]))

    def test_node_count_per_graph(self):
        tight = Limits(max_nodes_per_graph=3)
        validate_module(module([graph("g", [const(f"n{i}") for i in range(3)])]), tight)
        with self.assertRaises(NovaError) as ctx:
            validate_module(module([graph("g", [const(f"n{i}") for i in range(4)])]), tight)
        self.assertIn("limit of 3", str(ctx.exception))

    def test_total_nodes_graph_count_identifiers_and_capabilities(self):
        two = module([graph("a", [const("x"), const("y")]), graph("b", [const("x"), const("y")])])
        with self.assertRaises(NovaError):
            validate_module(two, Limits(max_total_nodes=3))
        with self.assertRaises(NovaError):
            validate_module(two, Limits(max_graphs=1))
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", [const("n" * 11)])]), Limits(max_identifier_length=10))
        with self.assertRaises(NovaError):
            validate_module(module([graph("g" * 11, [])]), Limits(max_identifier_length=10))
        caps = {f"c{i}": "Trace.Write" for i in range(3)}
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", [], capabilities=caps)]), Limits(max_capabilities_per_graph=2))

    def test_graph_count_limit_precedes_graph_name_indexing(self):
        class UninspectableGraph(dict):
            def get(self, key, default=None):
                raise AssertionError("graph names were inspected before the graph-count limit")

        hostile = module([UninspectableGraph(name="a"), UninspectableGraph(name="b")])
        with self.assertRaisesRegex(NovaError, "limit is 1"):
            validate_module(hostile, Limits(max_graphs=1))

    def test_oversized_graph_is_rejected_before_expensive_work(self):
        nodes = [const(f"n{i}") for i in range(DEFAULT_LIMITS.max_nodes_per_graph + 1)]
        start = time.monotonic()
        with self.assertRaises(NovaError):
            validate_module(module([graph("g", nodes)]))
        self.assertLess(time.monotonic() - start, 1.0)

    def test_limits_apply_to_interpreter_and_backend(self):
        m = module([graph("g", [const("a"), const("b")])])
        tight = Limits(max_nodes_per_graph=1)
        with self.assertRaises(NovaError):
            execute_module(m, limits=tight)
        with self.assertRaises(NovaError):
            compile_graph(m, limits=tight)


class ModuleInputSizeTests(unittest.TestCase):
    def test_path_and_inline_module_inputs_are_bounded_before_parsing(self):
        from unittest.mock import patch

        with patch("nova.core.MAX_MODULE_BYTES", 16):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "large.json"
                path.write_bytes(b" " * 17)
                with self.assertRaisesRegex(NovaError, "Module file exceeds 16 bytes"):
                    load_module(path)
            with self.assertRaisesRegex(NovaError, "Inline NOVA module exceeds 16 bytes"):
                load_module(" " * 17)

    def test_module_path_rejects_invalid_utf8_with_nova_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_bytes(bytes([255]))
            with self.assertRaisesRegex(NovaError, "not valid UTF-8"):
                load_module(path)


class HostileLiteralTests(unittest.TestCase):
    def test_huge_integer_in_text_is_a_nova_error(self):
        with self.assertRaises(NovaError):
            parse_text("graph g {\n  a: i32 = const " + "9" * 5000 + "\n}")

    def test_cli_reports_huge_json_integer_without_traceback(self):
        doc = ('{"format":"nova.graph/0.1","graphs":[{"name":"g","nodes":[{"id":"a","op":"core.const","version":1,'
               '"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":' + "9" * 5000 + "}}]}]}")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.json"
            path.write_text(doc, encoding="utf-8")
            out = subprocess.run([sys.executable, "-m", "nova.cli", str(path)], capture_output=True, text=True,
                                 env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("Traceback", out.stderr)


class BudgetMeterValidationTests(unittest.TestCase):
    def test_all_budget_charges_reject_negative_bool_and_non_integer_values(self):
        meter = BudgetMeter(Budgets(
            cpu_steps=10, memory_bytes=100, file_ops=10, network_ops=10, device_ops=10
        ))
        methods = (
            meter.charge_cpu, meter.charge_memory, meter.charge_file,
            meter.charge_network, meter.charge_device,
        )
        for charge in methods:
            for invalid in (-1, True, 1.5, "1"):
                with self.subTest(method=charge.__name__, invalid=invalid):
                    with self.assertRaises(ValueError):
                        charge(invalid)

    def test_meter_counts_runtime_nodes_memory_and_recursion(self):
        module = module([graph("g", [const("a")])])
        from nova.core import execute_module
        meter = BudgetMeter(Budgets(cpu_steps=2, memory_bytes=32, recursion_depth=1))
        execute_module(module, budget_meter=meter)
        self.assertEqual(meter.cpu_steps, 1)
        self.assertGreater(meter.memory_bytes, 0)
        self.assertEqual(meter.recursion_depth, 0)
        tight = BudgetMeter(Budgets(cpu_steps=0))
        with self.assertRaisesRegex(RuntimeError, "cpu_steps budget exceeded"):
            execute_module(module, budget_meter=tight)


if __name__ == "__main__":
    unittest.main()
