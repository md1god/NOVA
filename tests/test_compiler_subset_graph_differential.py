import json
import os, random, subprocess, unittest, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
CARGO = Path.home() / ".cargo" / "bin" / "cargo"
MANIFEST = ROOT / "bootstrap" / "compiler_rs" / "Cargo.toml"
NOVA_COMPILER = ROOT / "bootstrap" / "nova" / "compiler_subset_graph.nova"
from nova.text import parse_text
from nova.core import execute_module


def rust_compile(src: str):
    p = subprocess.run([str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST)], input=src, text=True, capture_output=True)
    if p.returncode == 0:
        return ("ok", p.stdout.strip())
    return ("err", p.stderr.strip())


def nova_compile(mod, src: str):
    try:
        out = execute_module(mod, "main", {}, {"source": src})["json"]
    except Exception as e:
        return ("trap", str(e))
    if out.startswith('{"format":"nova.graph/0.1"'):
        try:
            json.loads(out)
        except Exception:
            return ("malformed", out)
        return ("ok", out)
    return ("err", out)


BASE_VALID = [
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n}\n",
    "module m2\ngraph main {\n  x: i32 = const -7\n  t: bool = const true\n  f: bool = const false\n  out v = x\n}\n",
    "module m\ngraph main {\n  a: i32 = const 0\n  b: bool = const false\n  out a = a\n  out b = b\n}\n",
    "module m\ngraph main {\n  # comment\n  a: i32 = const 42\n\n  out r = a\n}\n",
    "module demo\ngraph main {\n  n: i32 = const -12\n  ok: bool = const true\n  out n = n\n  out ok = ok\n}\n",
]

# Excluded by name (outside this const-only compiler slice / not generated as supported):
# - op-call statements (core.* calls), graph input declarations, multi-graph modules
# - fn/match/let/if/loop constructs, string/bytes/f64 const types, import/extern/type decls
# - malformed module/graph headers or statement ordering (e.g. duplicate module, missing graph keyword,
#   statements outside graph) — structural syntax diagnostics parity not yet implemented
# - malformed binding syntax inside graph (missing ':'/'=') — not yet implemented
# - duplicate-arg / i32-range overflow rejection parity — pending (named)
EXCLUDED_BY_NAME = [
    "op-call statements",
    "graph input declarations",
    "multi-graph modules",
    "fn/match/let/if/loop constructs",
    "string/bytes/f64 const types",
    "import/extern/type declarations",
    "malformed module/graph header or statement ordering",
    "malformed binding syntax inside graph",
    "duplicate argument names (pending)",
    "i32 literal out-of-range (pending)",
]


def mutate(rng: random.Random, s: str) -> str:
    # Mutations keep overall module/graph structure intact (supported shape) and mutate tokens/values.
    ops = rng.randint(1, 2)
    for _ in range(ops):
        choice = rng.choice(["swap_type", "bad_name", "bad_val", "bad_out_name", "bad_out_ref", "extra_brace", "missing_module", "missing_graph_close"])
        if choice == "swap_type":
            s = s.replace("i32", "i64", 1) if rng.random() < 0.5 else s.replace("bool", "i32", 1)
        elif choice == "bad_name":
            s = s.replace("a:", 'a"b:', 1)
        elif choice == "bad_val":
            repls = ["const nope", "const true", "const false", "const -", "const 1.0", "const \"hi\""]
            # apply to an i32 const line when possible
            if "i32 = const" in s:
                # replace first i32 const value
                import re
                s = re.sub(r"(i32 = const )(-?\d+|true|false|nope)", lambda m: m.group(1) + rng.choice(repls), s, count=1)
            else:
                s = s.replace("const true", rng.choice(repls), 1)
        elif choice == "bad_out_name":
            s = s.replace("out r = a", 'out r" = a', 1)
        elif choice == "bad_out_ref":
            s = s.replace("out r = a", 'out r = a"b', 1)
        elif choice == "extra_brace":
            s = s + "}\n"
        elif choice == "missing_module":
            s = s.replace("module m\n", "", 1).replace("module m2\n", "", 1).replace("module demo\n", "", 1)
        elif choice == "missing_graph_close":
            if s.endswith("}\n"):
                s = s[:-2]
    return s


class CompilerSubsetGraphDifferentialTests(unittest.TestCase):
    def test_differential_mutations_match_rust(self):
        mod = parse_text(NOVA_COMPILER.read_text(encoding="utf-8"))
        rng = random.Random(20270102)
        cases = list(BASE_VALID)
        for _ in range(300):
            base = rng.choice(BASE_VALID)
            cases.append(mutate(rng, base))
        # targeted edge cases (supported-surface)
        cases.extend([
            "module m\ngraph main {\n  a: i32 = const 2147483647\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const -2147483648\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const -\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const 1.0\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: bool = const 1\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const true\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const 1\n  out  = a\n}\n",
        ])
        pending = {
            "module m\ngraph main {\n  a: i32 = const 2147483648\n  out r = a\n}\n",
            "module m\ngraph main {\n  a: i32 = const -2147483649\n  out r = a\n}\n",
        }
        mismatches = []
        for i, src in enumerate(cases):
            rk, rv = rust_compile(src)
            nk, nv = nova_compile(mod, src)
            if nk == "trap":
                mismatches.append(("trap", i, src[:80], nv[:120]))
                continue
            if src in pending:
                # named pending: must not trap/malformed
                if nk == "ok":
                    json.loads(nv)
                continue
            if rk == "ok":
                if nk != "ok" or nv != rv:
                    mismatches.append(("accept-mismatch", i, src[:120], rv[:120], nv[:120]))
            else:
                if nk != "err" or nv != rv:
                    mismatches.append(("reject-mismatch", i, src[:120], rv[:120], nv[:120]))
        if mismatches:
            msg = "\n".join(str(m) for m in mismatches[:20])
            self.fail(f"{len(mismatches)} mismatches (excluded by name: {EXCLUDED_BY_NAME}):\n{msg}")


if __name__ == "__main__":
    unittest.main()
