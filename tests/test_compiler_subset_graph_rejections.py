import os, subprocess, unittest, sys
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
        return ("ok", out)
    return ("err", out)


# cases the graph compiler must reject with same error output as Rust (byte-for-byte stderr line)
# and must never return partial/malformed graph JSON.
REJECTED_BOTH = [
    # missing module header
    "graph main {\n  a: i32 = const 1\n  out r = a\n}\n",
    # no graph
    "module m\n",
    # unclosed graph
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n",
    # extra closing brace
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n}\n}\n",
    # empty input
    "",
    # bad const type / unsupported const type
    "module m\ngraph main {\n  a: f64 = const 1.0\n  out r = a\n}\n",
    # name containing quote (must not emit malformed JSON)
    "module m\ngraph main {\n  a\"b: i32 = const 1\n  out r = a\n}\n",
    # type/name containing backslash (must not emit malformed JSON)
    "module m\ngraph main {\n  a\\b: i32 = const 1\n  out r = a\n}\n",
    # no out
    "module m\ngraph main {\n  a: i32 = const 1\n}\n",
    # invalid out (extra token)
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a b\n}\n",
    # unknown statement
    "module m\ngraph main {\n  foo\n}\n",
    # invalid identifier
    "module m\ngraph main {\n  1a: i32 = const 1\n  out r = 1a\n}\n",
]

# Shared rejection list cases that Rust rejects; NOVA graph compiler must also reject
# with same error output (byte-for-byte) OR be explicitly listed as pending.
PENDING_NOVA_GRAPH = {
    # needs arg tracking / op-call parsing (op calls are step 3) and i32 range validation
    "module m\ngraph main {\n  a: i32 = const 1\n  a: i32 = core.i32.add.checked(left: a, right: a, left: a)\n  out r = a\n}\n",
    "module m\ngraph main {\n  a: i32 = const 2147483648\n  out r = a\n}\n",
    "module m\ngraph main {\n  a: i32 = const -2147483649\n  out r = a\n}\n",
}


class CompilerSubsetGraphRejectionTests(unittest.TestCase):
    def test_rejections_match_rust_and_not_partial_json(self):
        mod = parse_text(NOVA_COMPILER.read_text(encoding="utf-8"))
        for src in REJECTED_BOTH:
            with self.subTest(src=src[:60]):
                rk, rv = rust_compile(src)
                nk, nv = nova_compile(mod, src)
                self.assertEqual(rk, "err", f"expected rust reject for {src!r}")
                self.assertNotEqual(nk, "trap", f"NOVA compiler trapped: {nv}")
                self.assertEqual(nk, "err", f"NOVA must reject, got: {nv[:200]}")
                self.assertFalse(nv.startswith('{"format"'), f"must not emit partial graph JSON: {nv[:200]}")
                self.assertEqual(nv, rv, f"error mismatch for {src!r}")

    def test_shared_rejection_list_cases(self):
        # Run the full shared rejection list against this program.
        # Cases in PENDING_NOVA_GRAPH are allowed to fail parity for now but must NOT
        # emit malformed/partial graph JSON or trap; Rust must reject them.
        from tests.test_compiler_subset_rejections import REJECTED_BOTH as SHARED
        mod = parse_text(NOVA_COMPILER.read_text(encoding="utf-8"))
        for src in SHARED:
            with self.subTest(src=src[:60]):
                rk, rv = rust_compile(src)
                self.assertEqual(rk, "err")
                nk, nv = nova_compile(mod, src)
                self.assertNotEqual(nk, "trap", f"NOVA compiler trapped: {nv}")
                if src in PENDING_NOVA_GRAPH:
                    # Pending parity: compiler does not detect this yet.
                    # Must not trap/crash; must not emit malformed partial JSON.
                    self.assertNotEqual(nk, "trap", f"NOVA compiler trapped: {nv}")
                    # If it emits JSON, it must be well-formed graph JSON (not partial garbage).
                    if nk == "ok":
                        self.assertTrue(nv.startswith('{"format":"nova.graph/0.1"'))
                    continue
                self.assertEqual(nk, "err", f"NOVA must reject: {src!r} got {nv[:200]}")
                self.assertFalse(nv.startswith('{"format"'), nv[:200])
                self.assertEqual(nv, rv)


if __name__ == "__main__":
    unittest.main()
