"""Browser/Python whitespace parity for identifier and reference fields.

Python's str.strip() removes a specific Unicode whitespace set; JavaScript's trim()
removes a different set (notably it removes U+FEFF BOM, which Python does NOT).
The browser verifier must match Python semantics for non-empty identifier/reference
validation.
"""

import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nova.receipt import digest, make_receipt, verify_receipt

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

# Exact Python str.strip() whitespace code points (verified against Python).
PYTHON_STRIP_WHITESPACE = [
    chr(cp)
    for cp in list(range(0x09, 0x0E))
    + list(range(0x1C, 0x21))
    + [0x85, 0xA0, 0x1680]
    + list(range(0x2000, 0x200B))
    + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000]
]
BOM = "\ufeff"


def run_js(receipts: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        for name, receipt in receipts.items():
            (Path(tmp) / f"{name}.json").write_text(json.dumps(receipt), encoding="utf-8")
        out = subprocess.run(
            [NODE, str(ROOT / "tests" / "js" / "verify_many.mjs"), tmp],
            capture_output=True,
            text=True,
            check=True,
        )
    return {k[:-5]: v for k, v in json.loads(out.stdout).items()}


def _simple_module(graph_name="main", node_id="value_node", output_name="answer", out_ref=None):
    ref = out_ref if out_ref is not None else f"{node_id}.value"
    return {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": graph_name,
                "nodes": [
                    {
                        "id": node_id,
                        "op": "core.const",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {"value": 7},
                    }
                ],
                "outputs": {output_name: ref},
            }
        ],
    }


def _region_module(then_name="branch", else_name="branch", branch_graph_name="branch"):
    return {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {
                        "id": "condition",
                        "op": "core.const",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "bool"},
                        "attributes": {"value": True},
                    },
                    {
                        "id": "selected",
                        "op": "core.region.if",
                        "version": 1,
                        "inputs": {"condition": "condition.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {"then": then_name, "else": else_name},
                    },
                ],
                "outputs": {"answer": "selected.value"},
            },
            {
                "name": branch_graph_name,
                "nodes": [
                    {
                        "id": "v",
                        "op": "core.const",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {"value": 7},
                    }
                ],
                "outputs": {"value": "v.value"},
            },
        ],
    }


def _trace_module(node_id="tr"):
    return {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "capabilities": {"t": "Trace.Write"},
                "nodes": [
                    {
                        "id": "v",
                        "op": "core.const",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {"value": 7},
                    },
                    {
                        "id": node_id,
                        "op": "core.i32.trace",
                        "version": 1,
                        "capability": "t",
                        "inputs": {"value": "v.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                ],
                "outputs": {"answer": f"{node_id}.value"},
            }
        ],
    }


def _valid_v1_receipt():
    return make_receipt(_simple_module(), "main")


def _valid_v3_receipt():
    return make_receipt(_trace_module())


def _reject_graph_name(ws):
    r = _valid_v1_receipt()
    r["graph"] = ws
    r["module"]["graphs"][0]["name"] = ws
    r["digests"]["module"] = digest(r["module"])
    return r


def _reject_node_id(ws):
    r = _valid_v1_receipt()
    g = r["module"]["graphs"][0]
    g["nodes"][0]["id"] = ws
    g["outputs"]["answer"] = f"{ws}.value"
    r["digests"]["module"] = digest(r["module"])
    return r


def _reject_output_name(ws):
    r = _valid_v1_receipt()
    g = r["module"]["graphs"][0]
    g["outputs"] = {ws: g["outputs"]["answer"]}
    r["digests"]["module"] = digest(r["module"])
    return r


def _reject_receipt_graph(ws):
    # Isolate top-level receipt.graph validation: keep module valid.
    r = _valid_v1_receipt()
    r["graph"] = ws
    return r


def _reject_region_then_else(ws):
    r = make_receipt(_region_module(), "main")
    r["module"]["graphs"][0]["nodes"][1]["attributes"] = {"then": ws, "else": ws}
    r["digests"]["module"] = digest(r["module"])
    return r


def _reject_trusted_base_field(group, key, ws):
    r = _valid_v3_receipt()
    r["trustedBase"][group][key] = ws
    r["digests"]["trustedBase"] = digest(r["trustedBase"])
    return r


def _reject_assumption_node(ws):
    r = _valid_v3_receipt()
    r["assumptions"][0]["node"] = ws
    r["digests"]["assumptions"] = digest(r["assumptions"])
    return r


def _accept_graph_name_bom():
    module = _simple_module(graph_name=BOM)
    return make_receipt(module, BOM)


def _accept_node_id_bom():
    module = _simple_module(node_id=BOM)
    return make_receipt(module, "main")


def _accept_output_name_bom():
    module = _simple_module(output_name=BOM)
    return make_receipt(module, "main")


def _accept_receipt_graph_bom():
    # Keep consistent so full verification passes the graph lookup.
    module = _simple_module(graph_name=BOM)
    return make_receipt(module, BOM)


def _accept_region_then_else_bom():
    module = _region_module(then_name=BOM, else_name=BOM, branch_graph_name=BOM)
    return make_receipt(module, "main")


def _accept_trusted_base_field_bom(group, key):
    r = _valid_v3_receipt()
    r["trustedBase"][group][key] = BOM
    r["digests"]["trustedBase"] = digest(r["trustedBase"])
    return r


def _accept_assumption_node_bom():
    # Make the trace node actually named BOM so assumptions match.
    module = _trace_module(node_id=BOM)
    return make_receipt(module, "main")


# Table-driven target fields.
REJECT_BUILDERS = [
    ("graph_name", _reject_graph_name),
    ("node_id", _reject_node_id),
    ("output_name", _reject_output_name),
    ("receipt_graph", _reject_receipt_graph),
    ("region_then_else", _reject_region_then_else),
    ("trusted_base.validator.name", lambda ws: _reject_trusted_base_field("validator", "name", ws)),
    ("trusted_base.validator.version", lambda ws: _reject_trusted_base_field("validator", "version", ws)),
    ("trusted_base.numericKernel.name", lambda ws: _reject_trusted_base_field("numericKernel", "name", ws)),
    ("trusted_base.numericKernel.version", lambda ws: _reject_trusted_base_field("numericKernel", "version", ws)),
    ("trusted_base.runtime.name", lambda ws: _reject_trusted_base_field("runtime", "name", ws)),
    ("trusted_base.runtime.version", lambda ws: _reject_trusted_base_field("runtime", "version", ws)),
    ("assumption_node", _reject_assumption_node),
]

ACCEPT_BOM_BUILDERS = [
    ("graph_name", _accept_graph_name_bom),
    ("node_id", _accept_node_id_bom),
    ("output_name", _accept_output_name_bom),
    ("receipt_graph", _accept_receipt_graph_bom),
    ("region_then_else", _accept_region_then_else_bom),
    ("trusted_base.validator.name", lambda: _accept_trusted_base_field_bom("validator", "name")),
    ("trusted_base.validator.version", lambda: _accept_trusted_base_field_bom("validator", "version")),
    ("trusted_base.numericKernel.name", lambda: _accept_trusted_base_field_bom("numericKernel", "name")),
    ("trusted_base.numericKernel.version", lambda: _accept_trusted_base_field_bom("numericKernel", "version")),
    ("trusted_base.runtime.name", lambda: _accept_trusted_base_field_bom("runtime", "name")),
    ("trusted_base.runtime.version", lambda: _accept_trusted_base_field_bom("runtime", "version")),
    ("assumption_node", _accept_assumption_node_bom),
]


@unittest.skipUnless(NODE, "node is not installed")
class BrowserPythonWhitespaceParityTests(unittest.TestCase):
    def test_python_strip_whitespace_codepoints_are_rejected_for_all_fields(self):
        # Table-driven over every Python strip whitespace code point and every
        # targeted identifier/reference field.
        self.assertEqual(len(PYTHON_STRIP_WHITESPACE), 29)
        for ws in PYTHON_STRIP_WHITESPACE:
            cases = {label: builder(ws) for label, builder in REJECT_BUILDERS}
            for label, receipt in cases.items():
                with self.subTest(codepoint=f"U+{ord(ws):04X}", field=label, side="python"):
                    self.assertTrue(verify_receipt(receipt), f"{label} should reject U+{ord(ws):04X}")
            js = run_js({f"ws_{ord(ws):04x}_{i}": r for i, r in enumerate(cases.values())})
            expected = {f"ws_{ord(ws):04x}_{i}": "failed" for i in range(len(cases))}
            with self.subTest(codepoint=f"U+{ord(ws):04X}", side="js"):
                self.assertEqual(js, expected)

    def test_bom_is_not_python_whitespace_for_all_fields(self):
        # U+FEFF is removed by JS trim() but NOT by Python strip(); both verifiers
        # must accept it as a non-empty identifier/reference character.
        cases = {label: builder() for label, builder in ACCEPT_BOM_BUILDERS}
        for label, receipt in cases.items():
            with self.subTest(field=label, side="python"):
                self.assertEqual(verify_receipt(receipt), [], f"{label} should accept BOM")
        js = run_js({f"bom_{i}": r for i, r in enumerate(cases.values())})
        expected = {f"bom_{i}": "verified" for i in range(len(cases))}
        self.assertEqual(js, expected)

    def test_source_guard_no_trim_for_semantic_nonempty_checks(self):
        # Semantic non-empty validation must use Python-whitespace semantics, not JS trim().
        text = (ROOT / "web" / "nova-verify.mjs").read_text(encoding="utf-8")
        self.assertNotIn(".trim()", text)
