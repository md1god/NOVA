"""Cross-implementation check: receipts made by Python must verify in the JavaScript verifier."""
import copy
import json
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nova.core import NovaError, execute_module
from nova.receipt import digest, make_receipt, verify_receipt
from nova.text import parse_text

from test_pybackend import _random_graph

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


def run_js(receipts: dict, details: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        for name, receipt in receipts.items():
            text = receipt if isinstance(receipt, str) else json.dumps(receipt)
            (Path(tmp) / f"{name}.json").write_text(text, encoding="utf-8")
        command = [NODE, str(ROOT / "tests" / "js" / "verify_many.mjs"), tmp]
        if details:
            command.append("--details")
        out = subprocess.run(command, capture_output=True, text=True, check=True)
    return {k[:-5]: v for k, v in json.loads(out.stdout).items()}


@unittest.skipUnless(NODE, "node is not installed")
class BrowserVerifierTests(unittest.TestCase):
    def test_python_receipts_verify_in_javascript(self):
        rng = random.Random(20261221)
        receipts, forged = {}, {}
        for i in range(300):
            module, provided = _random_graph(rng)
            try:
                execute_module(copy.deepcopy(module), None, {}, provided)
            except NovaError:
                # Python refuses to run it, so any claimed result is false; JS must not accept it.
                bad = {"format": "nova.receipt/0.1", "graph": "g", "module": module, "inputs": provided,
                       "result": {}, "digests": {"module": digest(module), "inputs": digest(provided),
                                                 "result": digest({})}, "backends": ["interpreter", "python"]}
                forged[f"forged{i}"] = bad
                continue
            receipts[f"ok{i}"] = make_receipt(module, inputs=provided)
        self.assertGreater(len(receipts), 100)
        self.assertGreater(len(forged), 10)
        got = run_js({**receipts, **forged})
        self.assertEqual({k for k in receipts if got[k] != "verified"}, set(), "valid receipts must verify")
        self.assertEqual({k for k in forged if got[k] == "verified"}, set(), "forged receipts must not verify")

    def test_examples_and_tampering(self):
        euler = make_receipt(str(ROOT / "examples" / "euler_primes.nova"))
        add = make_receipt(str(ROOT / "examples" / "inputs.nova"), inputs={"x": 40, "y": 2})
        tampered_result = copy.deepcopy(add)
        tampered_result["result"]["sum"] = 43
        tampered_result["digests"]["result"] = digest(tampered_result["result"])  # digest fixed up
        tampered_input = copy.deepcopy(add)
        tampered_input["inputs"]["x"] = 41
        garbage = {"format": "nova.receipt/0.1"}
        got = run_js({"euler": euler, "add": add, "bad_result": tampered_result, "bad_input": tampered_input,
                      "garbage": garbage, "notjson": "{oops", "list": "[]"})
        self.assertEqual(got, {"euler": "verified", "add": "verified", "bad_result": "failed",
                               "bad_input": "failed", "garbage": "failed", "notjson": "failed", "list": "failed"})

    def test_oversized_utf8_receipt_text_is_rejected_before_json_parse(self):
        script = """
import { MAX_RECEIPT_TEXT_BYTES, verifyReceiptText } from "./web/nova-verify.mjs";
const text = "€".repeat(Math.floor(MAX_RECEIPT_TEXT_BYTES / 3) + 1);
const result = await verifyReceiptText(text);
if (result.status !== "unsupported" || !result.problems[0].includes("byte verifier limit")) {
  process.exit(1);
}
"""
        proc = subprocess.run(
            [NODE, "--input-type=module", "-e", script],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_json_token_budget_runs_before_browser_json_parse(self):
        script = """
import { MAX_JSON_TOKENS, verifyReceiptText } from "./web/nova-verify.mjs";
const values = new Array(MAX_JSON_TOKENS + 1).fill("0").join(",");
const text = '{"data":[' + values + ']}';
const original = JSON.parse;
let parsed = false;
JSON.parse = (...args) => { parsed = true; return original(...args); };
let result;
try { result = await verifyReceiptText(text); }
finally { JSON.parse = original; }
if (parsed || result.status !== "unsupported" ||
    !result.problems[0].includes("token verifier limit")) process.exit(1);
const quoted = JSON.stringify({description: "[]{}:, ".repeat(80000)});
const quotedResult = await verifyReceiptText(quoted);
if (quotedResult.status === "unsupported") process.exit(2);
"""
        proc = subprocess.run(
            [NODE, "--input-type=module", "-e", script],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_loop_body_invalid_output_ports_are_not_verified(self):
        source = ROOT / "examples" / "collatz_loop.nova"
        receipt = make_receipt(str(source), "main", {"start": 27})
        forged = copy.deepcopy(receipt)
        body = next(g for g in forged["module"]["graphs"] if g["name"] == "step")
        body["outputs"]["continue"] = "go.missing"
        forged["digests"]["module"] = digest(forged["module"])
        self.assertEqual(run_js({"forged_loop": forged}), {"forged_loop": "failed"})

    def test_refinement_receipt_domain_is_checked(self):
        module = {
            "format": "nova.graph/0.1",
            "module": "refinement-demo",
            "graphs": [
                {
                    "name": "main",
                    "nodes": [
                        {
                            "id": "m",
                            "op": "core.input",
                            "version": 1,
                            "inputs": {},
                            "outputs": {"value": "i32"},
                            "attributes": {"refinement": {"name": "Month", "min": 1, "max": 12}},
                        }
                    ],
                    "outputs": {"m": "m.value"},
                }
            ],
        }
        ok = make_receipt(module, inputs={"m": 3})
        bad = copy.deepcopy(ok)
        bad["inputs"]["m"] = 13
        bad["digests"]["inputs"] = digest(bad["inputs"])
        bad["result"]["m"] = 13
        bad["digests"]["result"] = digest(bad["result"])
        got = run_js({"ok": ok, "bad_domain": bad})
        self.assertEqual(got["ok"], "verified")
        self.assertEqual(got["bad_domain"], "failed")

    def test_unsupported_is_never_verified(self):
        array_mod = {
            "format":"nova.graph/0.1","module":"m","graphs":[{"name":"main","nodes":[
                {"id":"c","op":"core.const","version":1,"inputs":{},"attributes":{"value":True},"outputs":{"value":"bool"}},
                {"id":"r","op":"core.bool.assert","version":1,"inputs":{"condition":"c.value"},"outputs":{"value":"bool"},"attributes":{}},
            ],"outputs":{"r":"r.value"}}]
        }
        array = make_receipt(array_mod)
        u64 = make_receipt(parse_text("module m\ngraph g {\n a: u64 = const 5\n out r = a\n}\n"))
        floaty = json.dumps(make_receipt(parse_text("module m\ngraph g {\n a: i32 = const 5\n out r = a\n}\n")))
        floaty = floaty.replace('"value": 5', '"value": 5.0')  # JSON.parse cannot tell 5.0 from 5
        got = run_js({"array": array, "u64": u64, "floaty": floaty})
        # A float where an i32 belongs is invalid, as it is for the Python validator.
        self.assertEqual(got, {"array": "unsupported", "u64": "verified", "floaty": "failed"})


    def test_fisher_exact_matches_python_reference_in_browser(self):
        module = parse_text("""module fisher
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out p = p
}
""")
        cases = {}
        for i, values in enumerate([
            (1, 9, 11, 3), (10, 5, 5, 10), (0, 4, 7, 2),
            (12, 0, 0, 8), (3, 7, 2, 8), (100, 200, 150, 250),
        ]):
            cases[f"fisher{i}"] = make_receipt(module, inputs=dict(zip(("a", "b", "c", "d"), values)))
        self.assertEqual(set(run_js(cases).values()), {"verified"})

    def test_prng_stats_ops_verify_in_browser(self):
        cases = {
            "perm_corr": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
  y: f64[] = const [1.0, 2.1, 2.9, 4.2, 5.1, 5.8]
  p: i32 = const 99
  seed: i32 = const 7
  r: f64 = core.stats.permutation_test.corr(x: x, y: y, permutations: p, seed: seed)
  out r = r
}
""")),
            "perm_mean_diff": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0]
  y: f64[] = const [3.0, 4.0, 5.0, 6.0]
  p: i32 = const 99
  seed: i32 = const 11
  r: f64 = core.stats.permutation_test.mean_diff(x: x, y: y, permutations: p, seed: seed)
  out r = r
}
""")),
            "perm_spearman": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0]
  y: f64[] = const [5.0, 6.0, 7.0, 8.0, 7.0]
  p: i32 = const 99
  seed: i32 = const 13
  r: f64 = core.stats.permutation_test.spearman(x: x, y: y, permutations: p, seed: seed)
  out r = r
}
""")),
            "boot_mean": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0]
  b: i32 = const 200
  seed: i32 = const 7
  alpha: f64 = const 0.05
  r: f64[] = core.stats.bootstrap_ci.mean(x: x, resamples: b, seed: seed, alpha: alpha)
  out r = r
}
""")),
            "boot_corr": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
  y: f64[] = const [1.0, 2.0, 2.9, 4.1, 4.9, 6.2]
  b: i32 = const 200
  seed: i32 = const 7
  alpha: f64 = const 0.05
  r: f64[] = core.stats.bootstrap_ci.corr(x: x, y: y, resamples: b, seed: seed, alpha: alpha)
  out r = r
}
""")),
            "boot_mean_diff": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [1.0, 2.0, 3.0, 4.0]
  y: f64[] = const [2.0, 3.0, 4.0, 5.0]
  b: i32 = const 200
  seed: i32 = const 7
  alpha: f64 = const 0.05
  r: f64[] = core.stats.bootstrap_ci.mean_diff(x: x, y: y, resamples: b, seed: seed, alpha: alpha)
  out r = r
}
""")),
            "boot_median": make_receipt(parse_text("""module m
graph main {
  x: f64[] = const [9.0, 1.0, 5.0, 3.0, 7.0, 2.0]
  b: i32 = const 200
  seed: i32 = const 7
  alpha: f64 = const 0.05
  r: f64[] = core.stats.bootstrap_ci.median(x: x, resamples: b, seed: seed, alpha: alpha)
  out r = r
}
""")),
            "scan_corr_p": make_receipt(parse_text("""module m
graph main {
  target: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
  matrix: f64[] = const [1.0, 6.0, 2.0, 5.0, 3.0, 4.0, 4.0, 3.0, 5.0, 2.0, 6.0, 1.0]
  cols: i32 = const 2
  p: i32 = const 99
  seed: i32 = const 7
  r: f64[] = core.stats.scan.corr.p(target: target, matrix: matrix, columns: cols, permutations: p, seed: seed)
  out r = r
}
""")),
            "scan_spearman_p": make_receipt(parse_text("""module m
graph main {
  target: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
  matrix: f64[] = const [1.0, 6.0, 2.0, 5.0, 3.0, 4.0, 4.0, 3.0, 5.0, 2.0, 6.0, 1.0]
  cols: i32 = const 2
  p: i32 = const 99
  seed: i32 = const 7
  r: f64[] = core.stats.scan.spearman.p(target: target, matrix: matrix, columns: cols, permutations: p, seed: seed)
  out r = r
}
""")),
        }
        self.assertEqual(set(run_js(cases).values()), {"verified"})


        cases = {
            "chi_square": make_receipt(parse_text("""module chi
 graph main {
  a: i32 = const 1
  b: i32 = const 9
  c: i32 = const 9
  d: i32 = const 1
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
""")),
            "p_adjust": make_receipt(parse_text("""module padjust
graph main {
  p: f64[] = const [0.01, 0.04, 0.03, 0.005]
  bonf: f64[] = core.stats.p_adjust.bonferroni(p: p)
  bh: f64[] = core.stats.p_adjust.bh(p: p)
  out bonferroni = bonf
  out bh = bh
}
""")),
            "confirm_bh": make_receipt(parse_text("""module confirm
graph main {
  input pd: f64[]
  input ed: f64[]
  input ph: f64[]
  input eh: f64[]
  alpha: f64 = const 0.05
  flags: f64[] = core.stats.confirm.bh(p_discovery: pd, effect_discovery: ed, p_holdout: ph, effect_holdout: eh, alpha: alpha)
  total: f64 = core.f64a.sum(array: flags)
  out flags = flags
  out total = total
}
"""), inputs={"pd": [0.01, 0.2, 0.03], "ed": [1.0, -1.0, 2.0], "ph": [0.02, 0.5, 0.04], "eh": [0.5, -0.5, 1.0]}),
            "split": make_receipt(parse_text("""module split
graph main {
  input x: f64[]
  input y: f64[]
  pct: i32 = const 40
  seed: i32 = const 11
  xd: f64[] = core.stats.split.discovery(x: x, holdout_percent: pct, seed: seed)
  xh: f64[] = core.stats.split.holdout(x: x, holdout_percent: pct, seed: seed)
  yd: f64[] = core.stats.split.discovery(x: y, holdout_percent: pct, seed: seed)
  yh: f64[] = core.stats.split.holdout(x: y, holdout_percent: pct, seed: seed)
  nd: i32 = core.f64a.len(array: xd)
  nh: i32 = core.f64a.len(array: xh)
  out nd = nd
  out nh = nh
  out xd = xd
  out xh = xh
  out yd = yd
  out yh = yh
}
"""), inputs={"x": [1.0, 2.0, 3.0, 4.0, 5.0], "y": [10.0, 20.0, 30.0, 40.0, 50.0]}),
        }
        got = run_js(cases)
        self.assertEqual(got, {k: "verified" for k in cases})

    def test_chi_square_small_p_values_match_python_in_browser(self):
        module = parse_text("""module chi
 graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.chi_square(a: a, b: b, c: c, d: d)
  out p = p
}
""")
        cases = {}
        # Reported bug: very small but representable p-values were rejected by the
        # browser's fixed-point Decimal scale.
        for i, values in enumerate([(300, 1, 1, 300), (400, 1, 1, 400)]):
            cases[f"edge{i}"] = make_receipt(module, inputs=dict(zip(("a", "b", "c", "d"), values)))
        rng = random.Random(20261228)
        for i in range(40):
            # Keep totals moderate but include values large enough to stress the
            # chi-square Decimal path; all tables must have non-zero margins.
            a = rng.randint(1, 2000)
            d = rng.randint(1, 2000)
            b = rng.randint(1, 2000)
            c = rng.randint(1, 2000)
            cases[f"rnd{i}"] = make_receipt(module, inputs={"a": a, "b": b, "c": c, "d": d})
        got = run_js(cases)
        self.assertEqual(got, {k: "verified" for k in cases})

    def _forge_inputs(self, receipt, inputs):
        forged = copy.deepcopy(receipt)
        forged["inputs"] = inputs
        forged["digests"]["inputs"] = digest(inputs)
        return forged

    def _power_module(self):
        return parse_text("""module power
graph main {
  input control: f64
  input treatment: f64
  input n: i32
  input simulations: i32
  input seed: i32
  input alpha: f64
  result: f64 = core.stats.power.two_proportion(control_probability: control, treatment_probability: treatment, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  out result = result
}
""")

    def _mde_module(self):
        return parse_text("""module mde
graph main {
  input control: f64
  input target: f64
  input n: i32
  input simulations: i32
  input seed: i32
  input alpha: f64
  result: f64 = core.stats.mde.two_proportion(control_probability: control, target_power: target, sample_size: n, simulations: simulations, seed: seed, alpha: alpha)
  out result = result
}
""")

    def test_power_two_proportion_matches_python_reference_in_browser(self):
        module = self._power_module()
        cases = {}
        for i, args in enumerate([
            (0.2, 0.5, 12, 120, 17, 0.05),
            (0.0, 1.0, 2, 17, -(2**31), 0.05),
            (0.0, 0.5, 3, 31, 2**31 - 1, 0.1),
            (0.25, 0.75, 4, 29, -1, 0.01),
            (0.5, 0.5, 5, 37, 0, 0.5),
            (0.9, 1.0, 6, 41, 123456789, 0.05),
            (0.0, 1.0, 200, 10, 9, 0.05),
            (0.2, 0.5, 12, 120, 17, 1e-12),
            (1.0, 1.0, 5, 20, 42, 0.05),
            (0.0, 0.0, 5, 20, 42, 0.05),
            (0.8, 0.2, 8, 50, 3, 0.05),
        ]):
            cases[f"power{i}"] = make_receipt(module, inputs=dict(zip(
                ("control", "treatment", "n", "simulations", "seed", "alpha"), args)))
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def test_mde_two_proportion_matches_python_reference_in_browser(self):
        module = self._mde_module()
        cases = {}
        for i, args in enumerate([
            (0.2, 0.65, 12, 120, 17, 0.05),
            (0.2, 0.5, 12, 120, 17, 0.05),
            (0.0, 0.5, 6, 41, -(2**31), 0.05),
            (0.5, 0.5, 5, 37, 0, 0.5),
            (0.0, 0.5, 8, 60, -12345, 0.05),
        ]):
            cases[f"mde{i}"] = make_receipt(module, inputs=dict(zip(
                ("control", "target", "n", "simulations", "seed", "alpha"), args)))
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def test_power_and_mde_invalid_inputs_fail_closed_in_browser(self):
        power = make_receipt(self._power_module(), inputs={
            "control": 0.2, "treatment": 0.5, "n": 12, "simulations": 120,
            "seed": 17, "alpha": 0.05})
        invalid_power = {
            "negative_probability": {"control": -0.1, "treatment": 0.5, "n": 12,
                                     "simulations": 120, "seed": 17, "alpha": 0.05},
            "small_sample": {"control": 0.2, "treatment": 0.5, "n": 1,
                             "simulations": 120, "seed": 17, "alpha": 0.05},
            "zero_simulations": {"control": 0.2, "treatment": 0.5, "n": 12,
                                 "simulations": 0, "seed": 17, "alpha": 0.05},
            "bad_alpha": {"control": 0.2, "treatment": 0.5, "n": 12,
                          "simulations": 120, "seed": 17, "alpha": 1.0},
            "work_limit": {"control": 0.2, "treatment": 0.5, "n": 1000,
                           "simulations": 100000, "seed": 17, "alpha": 0.05},
        }
        mde = make_receipt(self._mde_module(), inputs={
            "control": 0.2, "target": 0.65, "n": 12, "simulations": 120,
            "seed": 17, "alpha": 0.05})
        invalid_mde = {
            "control_one": {"control": 1.0, "target": 0.65, "n": 12,
                            "simulations": 120, "seed": 17, "alpha": 0.05},
            "target_one": {"control": 0.2, "target": 1.0, "n": 12,
                           "simulations": 120, "seed": 17, "alpha": 0.05},
            "unattainable": {"control": 0.2, "target": 0.999, "n": 2,
                             "simulations": 20, "seed": 17, "alpha": 0.05},
            "work_limit": {"control": 0.2, "target": 0.65, "n": 1000,
                           "simulations": 1000, "seed": 17, "alpha": 0.05},
        }
        cases = {name: self._forge_inputs(power, values) for name, values in invalid_power.items()}
        cases.update({f"mde_{name}": self._forge_inputs(mde, values)
                      for name, values in invalid_mde.items()})
        cases["replay_cap"] = self._forge_inputs(power, {
            "control": 0.2, "treatment": 0.5, "n": 1000, "simulations": 2000,
            "seed": 17, "alpha": 0.05})
        cases["mde_replay_cap"] = self._forge_inputs(mde, {
            "control": 0.2, "target": 0.65, "n": 1000, "simulations": 100,
            "seed": 17, "alpha": 0.05})
        got = run_js(cases)
        expected = {name: "failed" for name in list(invalid_power) + [f"mde_{n}" for n in invalid_mde]}
        expected.update({"replay_cap": "unsupported", "mde_replay_cap": "unsupported"})
        self.assertEqual(got, expected)

    def test_oracle_calibration_cases_verify_in_browser(self):
        from tools.power_reference_oracle import calibration_cases

        power_cases, mde_cases = calibration_cases()
        cases = {}
        for i, args in enumerate(power_cases):
            cases[f"cal_power{i}"] = make_receipt(self._power_module(), inputs=dict(zip(
                ("control", "treatment", "n", "simulations", "seed", "alpha"), args)))
        for i, args in enumerate(mde_cases):
            cases[f"cal_mde{i}"] = make_receipt(self._mde_module(), inputs=dict(zip(
                ("control", "target", "n", "simulations", "seed", "alpha"), args)))
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def _rank_module(self):
        return parse_text("""module rank
graph main {
  input x: f64[]
  result: f64[] = core.f64a.rank(array: x)
  out result = result
}
""")

    def _spearman_module(self):
        return parse_text("""module spearman
graph main {
  input x: f64[]
  input y: f64[]
  result: f64 = core.f64a.corr.spearman(x: x, y: y)
  out result = result
}
""")

    def _scan_corr_r_module(self):
        return parse_text("""module scanr
graph main {
  input target: f64[]
  input matrix: f64[]
  input columns: i32
  result: f64[] = core.stats.scan.corr.r(target: target, matrix: matrix, columns: columns)
  out result = result
}
""")

    def _scan_spearman_r_module(self):
        return parse_text("""module scansr
graph main {
  input target: f64[]
  input matrix: f64[]
  input columns: i32
  result: f64[] = core.stats.scan.spearman.r(target: target, matrix: matrix, columns: columns)
  out result = result
}
""")

    def test_rank_and_spearman_match_python_reference_in_browser(self):
        rank_mod = self._rank_module()
        sp_mod = self._spearman_module()
        cases = {
            "rank_simple": make_receipt(rank_mod, inputs={"x": [3.0, 1.0, 2.0]}),
            "rank_ties": make_receipt(rank_mod, inputs={"x": [10.0, 20.0, 20.0, 30.0]}),
            "rank_neg": make_receipt(rank_mod, inputs={"x": [-1.0, -3.0, -2.0, -2.0]}),
            "rank_const": make_receipt(rank_mod, inputs={"x": [5.0, 5.0, 5.0]}),
            "spearman_simple": make_receipt(sp_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0], "y": [10.0, 20.0, 30.0, 40.0]}),
            "spearman_inverse": make_receipt(sp_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0], "y": [40.0, 30.0, 20.0, 10.0]}),
            "spearman_ties": make_receipt(sp_mod, inputs={"x": [1.0, 2.0, 2.0, 3.0], "y": [1.0, 2.0, 3.0, 4.0]}),
            "spearman_ranked": make_receipt(sp_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0, 5.0], "y": [5.0, 6.0, 7.0, 8.0, 7.0]}),
            "spearman_large": make_receipt(sp_mod, inputs={"x": [1e200, 2e200, 3e200, 4e200], "y": [1e200, 2e200, 3e200, 4e200]}),
            "spearman_large_inv": make_receipt(sp_mod, inputs={"x": [1e200, 2e200, 3e200, 4e200], "y": [4e200, 3e200, 2e200, 1e200]}),
        }
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def test_scan_corr_and_spearman_r_match_python_reference_in_browser(self):
        corr_mod = self._scan_corr_r_module()
        sp_mod = self._scan_spearman_r_module()
        target = [1.0, 2.0, 3.0, 4.0, 5.0]
        # 5 rows x 3 columns, row-major
        matrix = [
            1.0, 5.0, 2.0,
            2.0, 4.0, 1.0,
            3.0, 3.0, 3.0,
            4.0, 2.0, 2.0,
            5.0, 1.0, 5.0,
        ]
        cases = {
            "scan_corr": make_receipt(corr_mod, inputs={"target": target, "matrix": matrix, "columns": 3}),
            "scan_spear": make_receipt(sp_mod, inputs={"target": target, "matrix": matrix, "columns": 3}),
        }
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def test_rank_spearman_scan_invalid_inputs_fail_closed_in_browser(self):
        rank_mod = self._rank_module()
        sp_mod = self._spearman_module()
        corr_scan_mod = self._scan_corr_r_module()
        rank = make_receipt(rank_mod, inputs={"x": [1.0, 2.0, 3.0]})
        sp = make_receipt(sp_mod, inputs={"x": [1.0, 2.0, 3.0], "y": [1.0, 2.0, 3.0]})
        scan = make_receipt(corr_scan_mod, inputs={"target": [1.0, 2.0, 3.0], "matrix": [1.0, 2.0, 3.0], "columns": 1})
        cases = {
            "rank_empty": self._forge_inputs(rank, {"x": []}),
            "spearman_length_mismatch": self._forge_inputs(sp, {"x": [1.0, 2.0], "y": [1.0, 2.0, 3.0]}),
            "spearman_constant": self._forge_inputs(sp, {"x": [1.0, 1.0, 1.0], "y": [1.0, 2.0, 3.0]}),
            "scan_bad_shape": self._forge_inputs(scan, {"target": [1.0, 2.0, 3.0], "matrix": [1.0, 2.0], "columns": 1}),
            "scan_bad_columns": self._forge_inputs(scan, {"target": [1.0, 2.0, 3.0], "matrix": [1.0, 2.0, 3.0], "columns": 0}),
        }
        got = run_js(cases)
        self.assertEqual(got, {k: "failed" for k in cases})

    def _var_module(self):
        return parse_text("""module var
graph main {
  input x: f64[]
  result: f64 = core.f64a.var.sample(array: x)
  out result = result
}
""")

    def _std_module(self):
        return parse_text("""module std
graph main {
  input x: f64[]
  result: f64 = core.f64a.std.sample(array: x)
  out result = result
}
""")

    def _append_module(self):
        return parse_text("""module app
graph main {
  input x: f64[]
  input v: f64
  result: f64[] = core.f64a.append(array: x, value: v)
  out result = result
}
""")

    def _pearson_module(self):
        return parse_text("""module pear
graph main {
  input x: f64[]
  input y: f64[]
  result: f64 = core.f64a.corr.pearson(x: x, y: y)
  out result = result
}
""")

    def _cohens_d_module(self):
        return parse_text("""module cd
graph main {
  input x: f64[]
  input y: f64[]
  result: f64 = core.stats.cohens_d(x: x, y: y)
  out result = result
}
""")

    def test_deterministic_stats_match_python_reference_in_browser(self):
        var_mod = self._var_module()
        std_mod = self._std_module()
        append_mod = self._append_module()
        pear_mod = self._pearson_module()
        cd_mod = self._cohens_d_module()
        cases = {
            "var_simple": make_receipt(var_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0]}),
            "std_simple": make_receipt(std_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0]}),
            "append": make_receipt(append_mod, inputs={"x": [1.0, 2.0], "v": 3.0}),
            "pearson": make_receipt(pear_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0], "y": [2.0, 4.0, 6.0, 8.0]}),
            "pearson_inv": make_receipt(pear_mod, inputs={"x": [1.0, 2.0, 3.0, 4.0], "y": [8.0, 6.0, 4.0, 2.0]}),
            "pearson_large": make_receipt(pear_mod, inputs={"x": [1e200, 2e200, 3e200, 4e200], "y": [4e200, 3e200, 2e200, 1e200]}),
            "cohens_d": make_receipt(cd_mod, inputs={"x": [1.0, 2.0, 3.0], "y": [2.0, 3.0, 4.0]}),
        }
        self.assertEqual(run_js(cases), {k: "verified" for k in cases})

    def test_fisher_exact_rejects_invalid_margins_in_browser(self):
        module = parse_text("""module fisher
graph main {
  input a: i32
  input b: i32
  input c: i32
  input d: i32
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out p = p
}
""")
        # Build a legitimate receipt first, then forge only the inputs and their digest.
        # make_receipt correctly rejects the invalid margins, so it cannot be used to create
        # the deliberately malformed receipt that the browser verifier must reject.
        receipt = make_receipt(module, inputs={"a": 1, "b": 1, "c": 2, "d": 1})
        receipt["inputs"] = {"a": 1, "b": 0, "c": 2, "d": 0}
        receipt["digests"]["inputs"] = digest(receipt["inputs"])
        self.assertEqual(run_js({"invalid": receipt}), {"invalid": "failed"})

    def test_edge_arithmetic_matches(self):
        src = """module m
graph g {
  input a: i32
  input b: i32
  q: i32 = core.i32.div.checked(left: a, right: b)
  r: i32 = core.i32.rem.checked(left: a, right: b)
  w: i32 = core.i32.mul.wrapping(left: a, right: b)
  out q = q
  out r = r
  out w = w
}
"""
        module = parse_text(src)
        cases = {}
        for i, (a, b) in enumerate([(-7, 2), (7, -2), (-7, -2), (-2**31, 2), (2**31 - 1, 2**31 - 1),
                                   (-2**31, 2**31 - 1), (5, 1), (0, -3)]):
            cases[f"c{i}"] = make_receipt(module, inputs={"a": a, "b": b})
        self.assertEqual(set(run_js(cases).values()), {"verified"})

    def test_seeded_receipt_mutations_never_crash_browser_verifier(self):
        from test_fuzz_deterministic import _mutate_json
        base = make_receipt(parse_text("module m\ngraph g {\n input x: f64\n"
                                       " r: f64 = core.f64.sqrt(value: x)\n out r = r\n}\n"),
                            inputs={"x": 4.0})
        self.assertEqual(run_js({"base": base}), {"base": "verified"})
        rng = random.Random(0x42524F57)  # "BROW"
        cases = {f"m{i}": _mutate_json(rng, base) for i in range(250)}
        got = run_js(cases)
        self.assertEqual(set(got), set(cases))
        self.assertTrue(set(got.values()) <= {"verified", "failed", "unsupported"})


@unittest.skipUnless(NODE, "node is not installed")
class BrowserVerifierContractTests(unittest.TestCase):
    """A receipt must never verify when the program's own contracts fail."""

    def forged(self, name, inputs):
        from nova.conformance import load_cases
        case = next(c for c in load_cases(ROOT / "conformance") if c.name == name)
        module = parse_text(case.path.read_text(encoding="utf-8"))
        stripped = copy.deepcopy(module)
        for graph in stripped["graphs"]:
            graph.pop("requires", None)
            graph.pop("ensures", None)
        result = execute_module(stripped, None, {}, inputs)  # what an implementation that ignores contracts computes
        return {"format": "nova.receipt/0.1", "graph": module["graphs"][0]["name"], "module": module,
                "inputs": inputs, "result": result,
                "digests": {"module": digest(module), "inputs": digest(inputs), "result": digest(result)},
                "backends": ["interpreter", "python"]}

    def test_failed_contracts_are_not_verified(self):
        got = run_js({
            "post": self.forged("contract-postcondition-fails", {"n": 60}),
            "pre": self.forged("contract-precondition-fails", {"n": -5}),
        })
        self.assertEqual(got, {"post": "failed", "pre": "failed"})

    def test_failed_precondition_preempts_unrelated_overflow(self):
        module = parse_text("""module m
graph main {
  high: i32 = const 2147483647
  one: i32 = const 1
  overflow: i32 = core.i32.add.checked(left: high, right: one)
  nope: bool = const false
  require nope
  out value = high
}
""")
        result = {"value": 2147483647}
        receipt = {
            "format": "nova.receipt/0.1", "graph": "main", "module": module, "inputs": {},
            "result": result,
            "digests": {"module": digest(module), "inputs": digest({}), "result": digest(result)},
            "backends": ["interpreter", "python"],
        }
        with self.assertRaisesRegex(NovaError, "precondition failed: nope"):
            execute_module(module, None, {}, {})
        detail = run_js({"precondition": receipt}, details=True)["precondition"]
        self.assertEqual(detail["status"], "failed")
        self.assertEqual(detail["problems"], ["Graph main: precondition failed: nope."])

    def test_holding_contracts_verify(self):
        receipt = make_receipt(str(ROOT / "conformance" / "valid" / "contracts-hold.nova"), inputs={"n": 7})
        self.assertEqual(run_js({"ok": receipt}), {"ok": "verified"})


@unittest.skipUnless(NODE, "node is not installed")
class BrowserVerifierUnknownFieldTests(unittest.TestCase):
    def test_backend_declaration_is_required_and_exact_for_both_formats(self):
        v1 = make_receipt(parse_text("module m\ngraph g {\n a: i32 = const 5\n out r = a\n}\n"))
        v2_source = """module c
graph main {
  input n: i32
  zero: i32 = const 0
  ok: bool = core.i32.gt(left: n, right: zero)
  ensure ok
  out n = n
}
"""
        v2 = make_receipt(parse_text(v2_source), inputs={"n": 1})
        cases = {}
        for version, base in (("v1", v1), ("v2", v2)):
            missing = copy.deepcopy(base)
            del missing["backends"]
            cases[f"{version}_missing"] = missing
            invalid_declarations = {
                "empty": [],
                "partial": ["interpreter"],
                "reversed": ["python", "interpreter"],
                "extra": ["interpreter", "python", "wasm"],
                "string": "interpreter,python",
                "null": None,
            }
            for label, invalid in invalid_declarations.items():
                bad = copy.deepcopy(base)
                bad["backends"] = invalid
                cases[f"{version}_{label}"] = bad
        got = run_js({**cases, "valid_v1": v1, "valid_v2": v2})
        expected = {key: "failed" for key in cases}
        expected.update({"valid_v1": "verified", "valid_v2": "verified"})
        self.assertEqual(got, expected)

    def test_unknown_fields_are_unsupported_not_verified(self):
        base = make_receipt(parse_text("module m\ngraph g {\n a: i32 = const 5\n out r = a\n}\n"))
        cases = {}
        for label, edit in {
            "graph": lambda r: r["module"]["graphs"][0].update({"future": 1}),
            "node": lambda r: r["module"]["graphs"][0]["nodes"][0].update({"future": 1}),
            "module": lambda r: r["module"].update({"future": 1}),
            "receipt": lambda r: r.update({"future": 1}),
        }.items():
            r = copy.deepcopy(base)
            edit(r)
            r["digests"] = {"module": digest(r["module"]), "inputs": digest(r["inputs"]), "result": digest(r["result"])}
            cases[label] = r
        got = run_js({**cases, "plain": base})
        self.assertEqual(got, {"graph": "unsupported", "node": "unsupported", "module": "unsupported",
                               "receipt": "unsupported", "plain": "verified"})


@unittest.skipUnless(NODE, "node is not installed")
class BrowserVerifierStrictNestedReceiptSchemaTests(unittest.TestCase):
    V2_SOURCE = """module v2
graph main {
  input n: i32
  zero: i32 = const 0
  positive: bool = core.i32.gt(left: n, right: zero)
  ensure positive
  out n = n
}
"""

    def test_python_and_browser_reject_the_same_noncanonical_receipt_shapes(self):
        valid = {
            "v1": make_receipt(parse_text("""module m
graph main {
  input x: i32
  out value = x
}
"""), inputs={"x": 5}),
            "v2": make_receipt(parse_text(self.V2_SOURCE), inputs={"n": 1}),
        }
        cases = {}
        for version, base in valid.items():
            mutations = {
                "module_text": lambda r: r.update({"module": json.dumps(r["module"], sort_keys=True)}),
                "inputs_pairs": lambda r: r.update({"inputs": [[k, v] for k, v in r["inputs"].items()]}),
                "graph_null": lambda r: r.update({"graph": None}),
                "result_scalar": lambda r: r.update({"result": 5}),
                "digest_extra": lambda r: r["digests"].update({"future": "0" * 64}),
            }
            if version == "v2":
                mutations["contracts_array"] = lambda r: r.update({"contracts": []})
            for label, mutate in mutations.items():
                bad = copy.deepcopy(base)
                mutate(bad)
                for field in ("module", "inputs", "result", "contracts"):
                    if field in bad and field in base and bad[field] != base[field]:
                        bad["digests"][field] = digest(bad[field])
                cases[f"{version}_{label}"] = bad

            missing = copy.deepcopy(base)
            del missing["digests"]["inputs"]
            cases[f"{version}_digest_missing"] = missing

        expected = {name: "failed" for name in cases}
        expected.update({f"valid_{name}": "verified" for name in valid})
        got = run_js({**cases, **{f"valid_{name}": r for name, r in valid.items()}})
        self.assertEqual(got, expected)

        # Keep the Python side of the agreement explicit as well; do not infer it
        # from the browser's result alone.
        for name, receipt in cases.items():
            with self.subTest(receipt=name):
                self.assertTrue(verify_receipt(receipt))


    def test_duplicate_json_object_keys_are_rejected_before_receipt_replay(self):
        base = make_receipt(parse_text("""module m
graph main {
  input x: i32
  out value = x
}
"""), inputs={"x": 5})
        raw = json.dumps(base, separators=(",", ":"))
        duplicate_top = raw.replace(
            '"format":"nova.receipt/0.1"',
            '"format":"nova.receipt/0.1","format":"nova.receipt/0.1"',
            1,
        )
        duplicate_nested = raw.replace(
            '"inputs":{"x":5}',
            '"inputs":{"x":5,"x":5}',
            1,
        )
        self.assertIn('"format":"nova.receipt/0.1","format"', duplicate_top)
        self.assertIn('"inputs":{"x":5,"x":5}', duplicate_nested)
        self.assertEqual(
            run_js({"top": duplicate_top, "nested": duplicate_nested}),
            {"top": "failed", "nested": "failed"},
        )


@unittest.skipUnless(NODE, "node is not installed")
class BrowserTotalModuleNodeLimitTests(unittest.TestCase):
    def test_total_nodes_across_graphs_cannot_exceed_python_default_limit(self):
        # Each graph remains below the 100,000 per-graph limit. The aggregate
        # crosses Python's 250,000 total-module-node limit.
        nodes_per_graph = 83_334
        module = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": name, "nodes": [{} for _ in range(nodes_per_graph)], "outputs": {}}
                for name in ("main", "aux1", "aux2")
            ],
        }
        receipt = {
            "format": "nova.receipt/0.1",
            "graph": "main",
            "module": module,
            "inputs": {},
            "result": {},
            "digests": {
                "module": digest(module),
                "inputs": digest({}),
                "result": digest({}),
            },
            "backends": ["interpreter", "python"],
        }
        detail = run_js({"over_total": receipt}, details=True)["over_total"]
        self.assertEqual(detail["status"], "failed")
        self.assertIn(
            "Module has more than 250000 nodes in total.",
            detail["problems"],
        )


@unittest.skipUnless(NODE, "node is not installed")
class BrowserUnicodeIdentifierLengthTests(unittest.TestCase):
    def _receipt(self, graph_name="main", node_id="answer_node"):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": graph_name,
                "nodes": [{
                    "id": node_id,
                    "op": "core.const",
                    "version": 1,
                    "inputs": {},
                    "outputs": {"value": "i32"},
                    "attributes": {"value": 7},
                }],
                "outputs": {"answer": f"{node_id}.value"},
            }],
        }
        return make_receipt(module, graph_name)

    def test_non_bmp_graph_name_uses_unicode_code_point_length(self):
        # Python len() counts these 129 supplementary-plane characters as 129;
        # JavaScript String.length counts 258 UTF-16 code units.
        receipt = self._receipt(graph_name="😀" * 129)
        self.assertEqual(verify_receipt(receipt), [])
        self.assertEqual(run_js({"unicode_graph": receipt}), {"unicode_graph": "verified"})

    def test_non_bmp_node_id_uses_unicode_code_point_length(self):
        node_id = "😀" * 129
        receipt = self._receipt(node_id=node_id)
        self.assertEqual(verify_receipt(receipt), [])
        self.assertEqual(run_js({"unicode_node": receipt}), {"unicode_node": "verified"})


@unittest.skipUnless(NODE, "node is not installed")
class BrowserPythonWhitespaceParityTests(unittest.TestCase):
    def _simple_receipt(self):
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [{
                    "id": "value_node",
                    "op": "core.const",
                    "version": 1,
                    "inputs": {},
                    "outputs": {"value": "i32"},
                    "attributes": {"value": 7},
                }],
                "outputs": {"answer": "value_node.value"},
            }],
        }
        return make_receipt(module)

    def test_bom_is_not_python_whitespace_for_graph_node_and_output_names(self):
        bom = "\ufeff"
        module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": bom,
                "nodes": [{
                    "id": bom,
                    "op": "core.const",
                    "version": 1,
                    "inputs": {},
                    "outputs": {"value": "i32"},
                    "attributes": {"value": 7},
                }],
                "outputs": {bom: f"{bom}.value"},
            }],
        }
        receipt = make_receipt(module, bom)
        self.assertEqual(verify_receipt(receipt), [])
        self.assertEqual(run_js({"bom_names": receipt}), {"bom_names": "verified"})

        region_module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "condition", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    {"id": "selected", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "condition.value"}, "outputs": {"value": "i32"},
                     "attributes": {"then": bom, "else": bom}},
                ],
                "outputs": {"answer": "selected.value"},
            }, {
                "name": bom,
                "nodes": [{"id": "v", "op": "core.const", "version": 1, "inputs": {},
                           "outputs": {"value": "i32"}, "attributes": {"value": 7}}],
                "outputs": {"value": "v.value"},
            }],
        }
        region_receipt = make_receipt(region_module, "main")
        self.assertEqual(verify_receipt(region_receipt), [])
        self.assertEqual(run_js({"bom_region": region_receipt}), {"bom_region": "verified"})

    def test_python_strip_controls_are_rejected_by_both_verifiers(self):
        control = "\x1c"
        base = self._simple_receipt()
        cases = {}

        graph_name = copy.deepcopy(base)
        graph_name["graph"] = control
        graph_name["module"]["graphs"][0]["name"] = control
        graph_name["digests"]["module"] = digest(graph_name["module"])
        cases["graph_name_control"] = graph_name

        node_id = copy.deepcopy(base)
        graph = node_id["module"]["graphs"][0]
        graph["nodes"][0]["id"] = control
        graph["outputs"]["answer"] = f"{control}.value"
        node_id["digests"]["module"] = digest(node_id["module"])
        cases["node_id_control"] = node_id

        output_name = copy.deepcopy(base)
        graph = output_name["module"]["graphs"][0]
        graph["outputs"] = {control: graph["outputs"]["answer"]}
        output_name["digests"]["module"] = digest(output_name["module"])
        cases["output_name_control"] = output_name

        region_module = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "condition", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    {"id": "selected", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "condition.value"}, "outputs": {"value": "i32"},
                     "attributes": {"then": "branch", "else": "branch"}},
                ],
                "outputs": {"answer": "selected.value"},
            }, {
                "name": "branch",
                "nodes": [{"id": "v", "op": "core.const", "version": 1, "inputs": {},
                           "outputs": {"value": "i32"}, "attributes": {"value": 7}}],
                "outputs": {"value": "v.value"},
            }],
        }
        region_receipt = make_receipt(region_module, "main")
        bad_region = copy.deepcopy(region_receipt)
        bad_region["module"]["graphs"][0]["nodes"][1]["attributes"] = {
            "then": control, "else": control
        }
        bad_region["digests"]["module"] = digest(bad_region["module"])
        cases["region_graph_attributes"] = bad_region

        for name, receipt in cases.items():
            with self.subTest(receipt=name):
                self.assertTrue(verify_receipt(receipt), name)

        self.assertEqual(
            run_js(cases),
            {name: "failed" for name in cases},
        )

if __name__ == "__main__":
    unittest.main()
