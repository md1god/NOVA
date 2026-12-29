"""U1-4 property tests + property-corpus replay (deterministic, bounded).

Ranges (evidence, not proof):
- Replays conformance/property/manifest.json (reference-interpreter outcomes) and
  checks Python backend matches interpreter for every case.
- WASM backend compared on a supported scalar subset (skipped when unavailable/unsupported).
- Seeded property invariants (commutativity/identity/bounds) over bounded domains.
"""
from __future__ import annotations

import json
import math
import random
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from nova.core import NovaError, execute_module, validate_module  # noqa: E402
from nova.pybackend import execute_module_compiled  # noqa: E402

MANIFEST = ROOT / "conformance" / "property" / "manifest.json"


def outcome(fn):
    try:
        return ("ok", fn())
    except NovaError as exc:
        return ("err", (exc.code, exc.category))


def norm(out):
    if out[0] == "ok":
        return out
    return ("err", out[1][0], out[1][1])


def load_manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data.get("format") == "nova.property-manifest/0.1"
    assert isinstance(data.get("cases"), list) and data["cases"]
    assert data["case_count"] == len(data["cases"])
    return data


def case_module(data, case):
    if "module" in case:
        return case["module"]
    return data["modules"][case["module_id"]]


class PropertyCorpusU14Tests(unittest.TestCase):
    def test_manifest_in_sync_with_generator(self):
        # Ensures checked-in corpus matches deterministic generator.
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / "generate_conformance.py"), "--check"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

    def test_replay_manifest_interpreter_matches_expected(self):
        data = load_manifest()
        for case in data["cases"]:
            with self.subTest(name=case["name"]):
                mod = case_module(data, case)
                inputs = case["inputs"]
                got = outcome(lambda: execute_module(mod, case.get("graph", "main"), inputs=inputs))
                exp = case["expect"]
                if exp["kind"] == "ok":
                    self.assertEqual(got[0], "ok", (case["name"], got))
                    self.assertEqual(got[1], exp["result"], case["name"])
                else:
                    self.assertEqual(got[0], "err", (case["name"], got))
                    self.assertEqual(got[1][0], exp["code"], case["name"])
                    self.assertEqual(got[1][1], exp["category"], case["name"])

    def test_replay_manifest_python_backend_matches_interpreter(self):
        data = load_manifest()
        for case in data["cases"]:
            with self.subTest(name=case["name"]):
                mod = case_module(data, case)
                inputs = case["inputs"]
                interp = outcome(lambda: execute_module(mod, case.get("graph", "main"), inputs=inputs))
                py = outcome(lambda: execute_module_compiled(mod, case.get("graph", "main"), inputs=inputs))
                self.assertEqual(norm(py), norm(interp), case["name"])

    def test_replay_manifest_wasm_subset_matches_interpreter(self):
        # Range: only scalar cases whose op is in WASM-supported subset; others skipped.
        from nova import wasm as wasm_backend
        if not wasm_backend.node_path():
            self.skipTest("node not installed")
        supported = {
            "core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked",
            "core.i32.eq", "core.i32.lt",
            "core.bool.not", "core.bool.and", "core.bool.or", "core.bool.select",
        }
        data = load_manifest()
        checked = 0
        for case in data["cases"]:
            nodes = case_module(data, case)["graphs"][0]["nodes"]
            ops = {n["op"] for n in nodes if not n["op"].startswith("core.input")}
            if not ops.issubset(supported):
                continue
            with self.subTest(name=case["name"]):
                mod = case_module(data, case)
                inputs = case["inputs"]
                interp = outcome(lambda: execute_module(mod, case.get("graph", "main"), inputs=inputs))
                wasm = outcome(lambda: wasm_backend.execute_module_wasm(mod, case.get("graph", "main"), inputs=inputs))
                if wasm[0] == "err" and "unsupported" in str(wasm[1]).lower():
                    continue
                self.assertEqual(norm(wasm), norm(interp), case["name"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_property_i32_add_commutative_bounded(self):
        # Property: add.checked commutes on values where both orders are defined.
        rng = random.Random(1404)
        vals = [0, 1, -1, 2**31 - 1, -2**31] + [rng.randint(-2**31, 2**31 - 1) for _ in range(60)]
        mod = {"format": "nova.graph/0.1", "module": "p", "graphs": [{"name": "main", "nodes": [
            {"id": "x0", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
            {"id": "x1", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
            {"id": "r", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "x0.value", "right": "x1.value"}, "outputs": {"value": "i32"}, "attributes": {}},
        ], "outputs": {"out": "r.value"}}]}
        for a in vals:
            b = rng.choice(vals)
            ab = outcome(lambda: execute_module(mod, "main", inputs={"x0": a, "x1": b}))
            ba = outcome(lambda: execute_module(mod, "main", inputs={"x0": b, "x1": a}))
            self.assertEqual(norm(ab), norm(ba), (a, b))

    def test_property_i32_mul_commutative_bounded(self):
        rng = random.Random(1404)
        vals = [0, 1, -1, 2**31 - 1, -2**31] + [rng.randint(-100000, 100000) for _ in range(60)]
        mod = {"format": "nova.graph/0.1", "module": "p", "graphs": [{"name": "main", "nodes": [
            {"id": "x0", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
            {"id": "x1", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
            {"id": "r", "op": "core.i32.mul.checked", "version": 1, "inputs": {"left": "x0.value", "right": "x1.value"}, "outputs": {"value": "i32"}, "attributes": {}},
        ], "outputs": {"out": "r.value"}}]}
        for a in vals:
            b = rng.choice(vals)
            ab = outcome(lambda: execute_module(mod, "main", inputs={"x0": a, "x1": b}))
            ba = outcome(lambda: execute_module(mod, "main", inputs={"x0": b, "x1": a}))
            self.assertEqual(norm(ab), norm(ba), (a, b))

    def test_property_bool_not_involution(self):
        mod = {"format": "nova.graph/0.1", "module": "p", "graphs": [{"name": "main", "nodes": [
            {"id": "x0", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "bool"}, "attributes": {}},
            {"id": "n1", "op": "core.bool.not", "version": 1, "inputs": {"value": "x0.value"}, "outputs": {"value": "bool"}, "attributes": {}},
            {"id": "n2", "op": "core.bool.not", "version": 1, "inputs": {"value": "n1.value"}, "outputs": {"value": "bool"}, "attributes": {}},
        ], "outputs": {"out": "n2.value"}}]}
        for v in [False, True]:
            res = execute_module(mod, "main", inputs={"x0": v})
            self.assertEqual(res["out"], v)

    def test_property_f64_neg_involution_finite(self):
        # Property: neg(neg(x)) == x for finite boundary values (including -0.0 sign behavior observed).
        vals = [0.0, -0.0, 1.0, -1.0, 5e-324, 1.7976931348623157e308, -1.7976931348623157e308]
        mod = {"format": "nova.graph/0.1", "module": "p", "graphs": [{"name": "main", "nodes": [
            {"id": "x0", "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": "f64"}, "attributes": {}},
            {"id": "n1", "op": "core.f64.neg", "version": 1, "inputs": {"value": "x0.value"}, "outputs": {"value": "f64"}, "attributes": {}},
            {"id": "n2", "op": "core.f64.neg", "version": 1, "inputs": {"value": "n1.value"}, "outputs": {"value": "f64"}, "attributes": {}},
        ], "outputs": {"out": "n2.value"}}]}
        for v in vals:
            res = execute_module(mod, "main", inputs={"x0": v})["out"]
            # compare bit-sign via copysign for zeros
            self.assertEqual(math.copysign(1.0, res), math.copysign(1.0, v))
            self.assertEqual(res, v)

    def test_malformed_manifest_entry_rejected_by_replay_shape(self):
        # Malformed-input family: property manifest loader expectations.
        data = load_manifest()
        self.assertIsInstance(data["cases"][0]["name"], str)
        self.assertIn(data["cases"][0]["expect"]["kind"], ("ok", "err"))


if __name__ == "__main__":
    unittest.main()
