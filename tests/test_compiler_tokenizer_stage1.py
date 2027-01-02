import json, os, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.text import parse_text
from nova.core import execute_module

CARGO = Path.home() / ".cargo" / "bin" / "cargo"
MANIFEST = ROOT / "bootstrap" / "compiler_rs" / "Cargo.toml"
NOVA_TOKENIZER = ROOT / "bootstrap" / "nova" / "compiler_subset.nova"

# Supported by NOVA tokenizer stage 2:
# module, graph, end, input(i32/bool), const(i32/bool incl negative), call(with args), out,
# comments/empty lines, empty-arg calls, multiple graphs, CRLF.
# Missing: rejected-input parity for duplicate-arg/i32-range/bad-const-type (Rust rejects now).
SOURCES = [
    "module m\ngraph g {\n}\n",
    "module hello\ngraph main {\n}\n",
    "module demo_tokenizer\ngraph empty_graph {\n}\n",
    "module a_b2\ngraph Z9 {\n}\n",
    "module nf1\ngraph main {\n  input x: i32\n  t: bool = const true\n  out y = x\n}\n",
    "module nf2\ngraph g {\n  a: i32 = const 5\n  b: i32 = const 6\n  r: bool = core.i32.eq(left: a, right: b)\n  out ok = r\n}\n",
    "module nf3\ngraph main {\n  n: i32 = const -1\n  out v = n\n}\n",
    "module nf_comments\n\n# header comment\ngraph main {\n  # decl\n  x: i32 = const 42\n  out r = x\n}\n",
    # non-fixture with comment + call
    "module nf4\ngraph calc {\n  # constants\n  a: i32 = const 10\n  b: i32 = const 3\n  s: i32 = core.i32.sub.checked(left: a, right: b)\n  out result = s\n}\n",
    # empty-arg call (non-fixture)
    "module nf_empty\ngraph main {\n  x: i32 = core.foo()\n  out v = x\n}\n",
    # multiple graphs (non-fixture)
    "module nf_multi\ngraph a {\n  x: i32 = const 1\n  out v = x\n}\ngraph b {\n  y: i32 = const 2\n  out v = y\n}\n",
    # CRLF (non-fixture)
    "module nf_crlf\r\ngraph main {\r\n  a: i32 = const 1\r\n  out r = a\r\n}\r\n",
    (ROOT / "bootstrap" / "nova" / "core_subset.nova").read_text(encoding="utf-8"),
]

class CompilerTokenizerStage2Tests(unittest.TestCase):
    def test_nova_tokenizer_program_parses(self):
        mod = parse_text(NOVA_TOKENIZER.read_text(encoding="utf-8"))
        self.assertEqual(mod["module"], "nova_compiler_tokenizer")

    def test_nova_tokenizer_matches_rust_for_supported_sources(self):
        mod = parse_text(NOVA_TOKENIZER.read_text(encoding="utf-8"))
        for src in SOURCES:
            with self.subTest(src=src[:40]):
                nova = execute_module(mod, "main", {}, {"source": src})["json"]
                rust = subprocess.run(
                    [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST), "--", "--tokenize"],
                    input=src, text=True, capture_output=True, check=True,
                ).stdout.strip()
                self.assertEqual(nova, rust)
                obj = json.loads(nova)
                self.assertIn("ok", obj)
                self.assertIsInstance(obj["ok"], list)

if __name__ == "__main__":
    unittest.main()
