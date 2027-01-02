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

# Shared rejected inputs (all must be rejected by Rust; NOVA tokenizer must also reject the
# "both" subset now, and the rest as NOVA rejection parity is added).
REJECTED_BOTH = [
    # no graph
    "module m\n",
    # unclosed graph
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n",
    # missing module header
    "graph main {\n}\n",
    # extra closing brace
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n}\n}\n",
    # empty input
    "",
]

REJECTED_RUST_NOW_NOVA_PENDING = [
    # duplicate arg names
    "module m\ngraph main {\n  a: i32 = const 1\n  b: i32 = const 2\n  s: i32 = core.i32.add.checked(left: a, left: b)\n  out r = s\n}\n",
    # i32 out of range
    "module m\ngraph main {\n  a: i32 = const 2147483648\n  out r = a\n}\n",
    "module m\ngraph main {\n  a: i32 = const -2147483649\n  out r = a\n}\n",
    # bad const type / unsupported statement
    "module m\ngraph main {\n  a: f64 = const 1\n  out r = a\n}\n",
]

def rust_tokenize(src):
    p = subprocess.run(
        [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST), "--", "--tokenize"],
        input=src, text=True, capture_output=True,
    )
    return p.stdout.strip()

def rust_compile(src):
    return subprocess.run(
        [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST)],
        input=src, text=True, capture_output=True,
    )

class CompilerSubsetRejectionTests(unittest.TestCase):
    def test_rust_tokenize_rejects_all_shared_cases(self):
        for src in REJECTED_BOTH + REJECTED_RUST_NOW_NOVA_PENDING:
            with self.subTest(src=src[:40]):
                out = rust_tokenize(src)
                obj = json.loads(out)
                self.assertIn("err", obj, out)

    def test_rust_compile_rejects_all_shared_cases(self):
        for src in REJECTED_BOTH + REJECTED_RUST_NOW_NOVA_PENDING:
            with self.subTest(src=src[:40]):
                p = rust_compile(src)
                self.assertNotEqual(p.returncode, 0)

    def test_nova_tokenizer_rejects_shared_cases_supported_now(self):
        mod = parse_text(NOVA_TOKENIZER.read_text(encoding="utf-8"))
        for src in REJECTED_BOTH:
            with self.subTest(src=src[:40]):
                nova = execute_module(mod, "main", {}, {"source": src})["json"]
                rust = rust_tokenize(src)
                self.assertEqual(nova, rust)

if __name__ == "__main__":
    unittest.main()
