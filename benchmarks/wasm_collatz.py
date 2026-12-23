"""Collatz loop throughput: WebAssembly (Node) vs Python backend vs reference interpreter.

Usage:  PYTHONPATH=src python benchmarks/wasm_collatz.py [--json out.json]

Workload: examples/collatz_loop.nova run for every start in 1..N (N differs per backend so each takes
a bounded time). Throughput = loop-body evaluations per second = sum(steps + 1) / seconds.
  wasm         module compiled and instantiated once; calls timed inside Node (performance.now()),
               so process start, compilation and instantiation are excluded
  python       compile_graph once, then .run() per start (validation excluded)
  interpreter  execute_module per start (validates the module on every call, as the API does)
Results are cross-checked: the total step count for starts 1..CHECK_N must agree across all three.
One indicative run on shared hardware; not a statement about native code or other toolchains.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from nova import wasm  # noqa: E402
from nova.core import execute_module, load_module  # noqa: E402
from nova.pybackend import compile_graph as py_compile  # noqa: E402

CHECK_N = 300
JS = r"""
const {wasm, n} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const inst = new WebAssembly.Instance(new WebAssembly.Module(Buffer.from(wasm, 'base64')), {});
const run = inst.exports.run, out0 = inst.exports.out0;
let total = 0n, check = 0n;
const t0 = performance.now();
for (let s = 1; s <= n; s++) {
  if (run(BigInt(s)) !== 0) throw new Error('status');
  const steps = out0.value; total += steps + 1n; if (s <= %d) check += steps;
}
const ms = performance.now() - t0;
console.log(JSON.stringify({ms, iterations: total.toString(), check: check.toString()}));
""" % CHECK_N


def timed(fn, n):
    t0 = time.perf_counter()
    iterations = check = 0
    for s in range(1, n + 1):
        steps = fn(s)
        iterations += steps + 1
        if s <= CHECK_N:
            check += steps
    return {"ms": (time.perf_counter() - t0) * 1000, "iterations": iterations, "check": check}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--n-wasm", type=int, default=200_000)
    ap.add_argument("--n-python", type=int, default=3_000)
    ap.add_argument("--n-interp", type=int, default=400)
    args = ap.parse_args()
    module = load_module(ROOT / "examples" / "collatz_loop.nova")
    program = wasm.compile_graph(module)
    proc = subprocess.run([wasm.node_path(), "-e", JS], capture_output=True, text=True, check=True,
                          input=json.dumps({"wasm": __import__("base64").b64encode(program.wasm).decode(), "n": args.n_wasm}))
    w = json.loads(proc.stdout)
    w["iterations"], w["check"] = int(w["iterations"]), int(w["check"])
    compiled = py_compile(module)
    p = timed(lambda s: compiled.run(None, {"start": s})["steps"], args.n_python)
    i = timed(lambda s: execute_module(module, None, None, {"start": s})["steps"], args.n_interp)
    assert w["check"] == p["check"] == i["check"], (w["check"], p["check"], i["check"])
    rows = {"wasm": (w, args.n_wasm), "python backend": (p, args.n_python), "interpreter": (i, args.n_interp)}
    report = {"node": subprocess.run([wasm.node_path(), "--version"], capture_output=True, text=True).stdout.strip(),
              "python": platform.python_version(), "platform": platform.platform(), "cpu_count": __import__("os").cpu_count(),
              "wasm_binary_bytes": len(program.wasm), "check_total_steps_1_to_300": w["check"], "results": {}}
    for name, (r, n) in rows.items():
        rate = r["iterations"] / (r["ms"] / 1000)
        report["results"][name] = {"starts": n, "iterations": r["iterations"], "ms": round(r["ms"], 1),
                                   "iterations_per_second": round(rate)}
        print(f"{name:15s} starts={n:7d} iterations={r['iterations']:10d} time={r['ms']:9.1f} ms  {rate:14,.0f} iter/s")
    base = report["results"]["python backend"]["iterations_per_second"]
    print(f"wasm / python backend = {report['results']['wasm']['iterations_per_second'] / base:.0f}x; "
          f"wasm / interpreter = {report['results']['wasm']['iterations_per_second'] / report['results']['interpreter']['iterations_per_second']:.0f}x")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
